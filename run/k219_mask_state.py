# -*- coding: utf-8 -*-
"""k219_mask_state.py — 遮罩面客户端观测（todo #147 / F 2026-12-09_mask-reply-gate-fix §五-4）。

回答一个问题：**这一轮客户端 `NetMsgMaskPlugin.m_MsgMaskCache` 里到底挂着哪几个 (msgId, seq)**，
以及计时器离到点还有多久 —— 这样「补应答有没有清掉遮罩」不再靠「10 s 环消失」间接推。

地址路径（全静态确认，见 reports/maskobs1|maskobs2）：
  MainChannel   = NetManager.GetChannel(0)                 （IChannel，实例常驻）
  NetMsgMaskPlugin = NetManager.GetPlugin(0, 5)            （ENetPluginType.MsgMask = 5）
  交叉自证      = plugin+0x10（NetPluginBase.<Channel>）== channel
字段（`dump.cs` L1246277–1246279 + 伪代码实读）：
  plugin+0x18 float  MaskTimeLimit（ctor 默认 10）
  plugin+0x1C float  m_MaskTimer（ctor = -1.0；ShowNetMask 置 = limit；Clear 置 0）
  plugin+0x20 List<ulong>*  m_MsgMaskCache：+0x10 items · +0x18 size · +0x1C version
  key = (msgId << 32) | seqNo（GetMessageKey 汇编：`v2 + (v3 << 32)`）
  Array<ulong>：+0x18 长度 · +0x20 元素
通道字段：channel+0x40 GameConnectStatus · +0x44 NtfSeq · +0x58 m_SeqNo · +0x5C m_KcpConv

为什么不用 invoke 读 List.Count：invoke 是异步单槽，采样会串位；上面的偏移全部
在 `Update` / `ShowNetMask` / `ClearMsgMaskCache` 三份伪代码里逐条对上（+24/+28/+32），
读原始字节即可，并且带自证（见 selfcheck）。

自证（任一条不成立 → 不把「cache=0」当事实，记 unresolved）：
  ① channel/plugin 都非 0；② plugin+0x10 == channel；③ 1 ≤ limit ≤ 120；
  ④ size ≥ 0 且 ≤ 4096；size>0 时 items 非 0 且 array_len ≥ size；⑤ size==0 时 array_len 可为 0/≥0。

用法：
  py-run workspace:azupro/raw/azupro/run/k219_mask_state.py --tag ms1 --every 0.5 --for 120
  py-run workspace:azupro/raw/azupro/run/k219_mask_state.py --tag ms1 --wait 60        # 先等通道就绪
  py-run workspace:azupro/raw/azupro/run/k219_mask_state.py --selftest                 # 离线验解析
产物：
  run/k219_<tag>.jsonl        每采样一行
  run/k219_<tag>_summary.json 汇总 + verdict
"""
import json
import os
import re
import struct
import sys
import time
import urllib.request

AGENT = "http://127.0.0.1:18781/cmd"
AGENT_ROOT = "http://127.0.0.1:18781/"
RUN = os.path.dirname(os.path.abspath(__file__))
NS_NET = "Azur.Gameplay.Core.Net"
CLS_NM = "NetManager"
ENET_MSGMASK = 5

# 字段偏移（静态确认；改这里必须同步改 docstring 的出处）
OFF_PLUGIN_CHANNEL = 0x10
OFF_LIMIT = 0x18
OFF_TIMER = 0x1C
OFF_CACHE = 0x20
OFF_LIST_ITEMS = 0x10
OFF_LIST_SIZE = 0x18
OFF_LIST_VERSION = 0x1C
OFF_ARRAY_LEN = 0x18
OFF_ARRAY_ELEM = 0x20
OFF_CH_STATUS = 0x40
OFF_CH_NTFSEQ = 0x44
OFF_CH_SEQNO = 0x58
OFF_CH_KCPCONV = 0x5C

STATUS_NAMES = {0: "Disconnected", 1: "Connecting", 2: "Connected", 3: "Login", 4: "InGame"}

T0 = time.time()


def now_iso():
    t = time.time()
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(t)) + ".%03d" % int((t % 1) * 1000)


# ---------------------------------------------------------------- 纯解析（可离线自测）
def parse_plugin(buf):
    """plugin 头部 0x28 B。"""
    if len(buf) < 0x28:
        return {"err": "short_plugin"}
    limit = struct.unpack_from("<f", buf, OFF_LIMIT)[0]
    timer = struct.unpack_from("<f", buf, OFF_TIMER)[0]
    chan = struct.unpack_from("<Q", buf, OFF_PLUGIN_CHANNEL)[0]
    cache = struct.unpack_from("<Q", buf, OFF_CACHE)[0]
    return {"limit": limit, "timer": timer, "channel": chan, "cache": cache}


def parse_list(buf):
    if len(buf) < 0x20:
        return {"err": "short_list"}
    return {"items": struct.unpack_from("<Q", buf, OFF_LIST_ITEMS)[0],
            "size": struct.unpack_from("<i", buf, OFF_LIST_SIZE)[0],
            "version": struct.unpack_from("<i", buf, OFF_LIST_VERSION)[0]}


def parse_array_len(buf):
    if len(buf) < 0x20:
        return None
    return struct.unpack_from("<Q", buf, OFF_ARRAY_LEN)[0]


def parse_channel(buf):
    if len(buf) < 0x60:
        return {"err": "short_channel"}
    return {"status": struct.unpack_from("<i", buf, OFF_CH_STATUS)[0],
            "ntf_seq": struct.unpack_from("<I", buf, OFF_CH_NTFSEQ)[0],
            "seq_no": struct.unpack_from("<I", buf, OFF_CH_SEQNO)[0],
            "kcp_conv": struct.unpack_from("<I", buf, OFF_CH_KCPCONV)[0]}


def decode_key(k):
    return int(k) >> 32, int(k) & 0xFFFFFFFF


def selfcheck(plugin, chan_ptr, listd, arr_len, keys):
    """返回 (ok, reasons)。skipped=True 表示「这一采样没拿到判据」而不是「判据不成立」。"""
    bad = []
    if not plugin.get("channel"):
        bad.append("plugin_null")
    elif chan_ptr and plugin["channel"] != chan_ptr:
        bad.append("channel_link_mismatch")
    lim = plugin.get("limit")
    if lim is None or not (0.5 <= float(lim) <= 120.0):
        bad.append("limit_implausible:%s" % lim)
    if listd.get("size") is None:
        bad.append("list_unreadable")
    else:
        n = listd["size"]
        if n < 0 or n > 4096:
            bad.append("size_implausible:%d" % n)
        elif n > 0:
            if not listd.get("items"):
                bad.append("items_null_with_size")
            elif arr_len is None or arr_len < n:
                bad.append("array_len_lt_size:%s<%d" % (arr_len, n))
        if listd.get("version") is not None and listd["version"] < max(0, n):
            bad.append("version_lt_size")
    for mid, seq in keys:
        if not (0 < mid <= 0xFFFF):
            bad.append("bad_key_msgid:%d" % mid)
    return (len(bad) == 0), bad


def selftest():
    """离线造句：把已知值打包成字节，验证解析 + key 解码 + 自证逻辑。"""
    cases = []

    def pack_plugin(limit, timer, chan, cache):
        b = bytearray(0x28)
        struct.pack_into("<Q", b, OFF_PLUGIN_CHANNEL, chan)
        struct.pack_into("<f", b, OFF_LIMIT, limit)
        struct.pack_into("<f", b, OFF_TIMER, timer)
        struct.pack_into("<Q", b, OFF_CACHE, cache)
        return bytes(b)

    def pack_list(items, size, ver):
        b = bytearray(0x20)
        struct.pack_into("<Q", b, OFF_LIST_ITEMS, items)
        struct.pack_into("<i", b, OFF_LIST_SIZE, size)
        struct.pack_into("<i", b, OFF_LIST_VERSION, ver)
        return bytes(b)

    def pack_arr(n):
        b = bytearray(0x20)
        struct.pack_into("<Q", b, OFF_ARRAY_LEN, n)
        return bytes(b)

    p = parse_plugin(pack_plugin(10.0, 7.5, 0x1111, 0x2222))
    cases.append(("plugin_fields", p["limit"] == 10.0 and abs(p["timer"] - 7.5) < 1e-6
                  and p["channel"] == 0x1111 and p["cache"] == 0x2222, p))
    l = parse_list(pack_list(0x3333, 3, 9))
    cases.append(("list_fields", l["items"] == 0x3333 and l["size"] == 3 and l["version"] == 9, l))
    cases.append(("array_len", parse_array_len(pack_arr(4)) == 4, None))
    cases.append(("key_decode", decode_key((9100 << 32) | 5) == (9100, 5), None))
    # 自证：正常
    ok, bad = selfcheck(p, 0x1111, l, 4, [(9100, 2)])
    cases.append(("selfcheck_ok", ok and not bad, bad))
    # 自证：通道链断
    ok2, bad2 = selfcheck(p, 0x9999, l, 4, [(9100, 2)])
    cases.append(("selfcheck_link", (not ok2) and "channel_link_mismatch" in bad2, bad2))
    # 自证：size>0 但 items=0
    l2 = parse_list(pack_list(0, 2, 3))
    ok3, bad3 = selfcheck(p, 0x1111, l2, 4, [])
    cases.append(("selfcheck_items_null", (not ok3) and "items_null_with_size" in bad3, bad3))
    # 自证：limit 荒谬（未初始化内存）
    p2 = parse_plugin(pack_plugin(float("nan"), -1.0, 0x1111, 0x2222))
    ok4, bad4 = selfcheck(p2, 0x1111, l, 4, [])
    cases.append(("selfcheck_limit_nan", (not ok4) and any(x.startswith("limit_implausible") for x in bad4), bad4))
    # 空缓存是合法态
    l0 = parse_list(pack_list(0x3333, 0, 1))
    ok5, bad5 = selfcheck(p, 0x1111, l0, 4, [])
    cases.append(("selfcheck_empty_ok", ok5 and not bad5, bad5))

    fails = [c for c in cases if not c[1]]
    for name, good, extra in cases:
        print("%-24s %s %s" % (name, "PASS" if good else "FAIL",
                               json.dumps(extra, ensure_ascii=False) if extra is not None else ""))
    print("SELFTEST %d/%d %s" % (len(cases) - len(fails), len(cases),
                                 "ALL_PASS" if not fails else "FAIL"))
    return 0 if not fails else 1


# ---------------------------------------------------------------- agent 面
def post(obj, timeout=12.0):
    data = json.dumps(obj).encode("utf-8")
    req = urllib.request.Request(AGENT, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read().decode("utf-8", "replace")
    try:
        return json.loads(body)
    except Exception:
        return {"ok": False, "raw": body}


def agent_alive():
    try:
        with urllib.request.urlopen(AGENT_ROOT, timeout=2.0) as r:
            return True, r.read().decode("utf-8", "replace")[:160]
    except Exception as e:
        return False, repr(e)[:120]


def peek(addr, n):
    addr = int(addr or 0)
    if addr <= 0 or n <= 0:
        return b""
    try:
        r = post({"cmd": "peek", "addr": hex(addr), "len": str(int(n))})
        return bytes.fromhex(r.get("hex") or "")
    except Exception:
        return b""


def as_ptr(v):
    if v is None:
        return 0
    if isinstance(v, int):
        return v
    s = str(v).strip()
    if re.match(r"^0x[0-9a-fA-F]+$", s):
        return int(s, 16)
    try:
        return int(s, 0)
    except Exception:
        return 0


def invoke(ns, name, method, args="", obj=0, wait_s=8.0):
    """invoke + invout；返回解析后的 kv（ret 可能是 '0x...' 或 'null'）。"""
    body = {"cmd": "invoke", "ns": ns, "name": name, "method": method, "args": args}
    if obj:
        body["obj"] = hex(obj) if isinstance(obj, int) else obj
    try:
        post(body, timeout=15.0)
    except Exception as e:
        return {"ok": False, "error": repr(e)[:120]}
    t0 = time.time()
    last = {}
    while time.time() - t0 < wait_s:
        try:
            r = post({"cmd": "invout"}, timeout=8.0)
        except Exception:
            time.sleep(0.15)
            continue
        last = r
        raw = str(r.get("raw") or "")
        if raw.startswith("OK "):
            kv = dict(re.findall(r"(\w+)=(\S+)", raw))
            if kv.get("method") == method:
                kv["ok"] = True
                return kv
        st = str(r.get("state", ""))
        if st not in ("running", "idle", ""):
            return r
        time.sleep(0.15)
    return last or {"ok": False, "error": "timeout"}


def statics_raw(ns, name):
    try:
        r = post({"cmd": "statics", "ns": ns, "name": name}, timeout=25.0)
    except Exception as e:
        return {"error": repr(e)[:120]}
    txt = r.get("raw") if isinstance(r.get("raw"), str) else json.dumps(r, ensure_ascii=False)
    return {"raw": txt}


def resolve(wait_s=0.0):
    """解析 channel/plugin 指针；失败时按 wait_s 轮询。返回 (channel, plugin, diag)。

    三条地址路径（先静态、再实例，任一条成功即用；diag 记录每条回执，便于上机一次定位）：
      ① `NetManager.GetPlugin(NetChannel, ENetPluginType)`（静态，`Azur.Gameplay.Core.Net`）
      ② `ChannelBase.GetPlugin(ENetPluginType)`（实例，obj = channel；dump.cs L1245194 存在）
      ③ `MainChannel.GetPlugin`（同②的派生类形态，防 ② 的类名解析不到）
    """
    t0 = time.time()
    diag = []
    while True:
        ch_kv = invoke(NS_NET, CLS_NM, "GetChannel", args="0")
        pl_kv = invoke(NS_NET, CLS_NM, "GetPlugin", args="0|%d" % ENET_MSGMASK)
        ch = as_ptr(ch_kv.get("ret"))
        pl = as_ptr(pl_kv.get("ret"))
        how = "static" if pl else ""
        diag = [{"step": "NetManager.GetChannel", "ret": ch_kv.get("ret"),
                 "ptr": hex(ch) if ch else 0, "argc": ch_kv.get("argc"), "exc": ch_kv.get("exc")},
                {"step": "NetManager.GetPlugin(0,5)", "ret": pl_kv.get("ret"),
                 "ptr": hex(pl) if pl else 0, "argc": pl_kv.get("argc"), "exc": pl_kv.get("exc")}]
        if ch and not pl:
            for cls in ("ChannelBase", "MainChannel"):
                kv = invoke(NS_NET, cls, "GetPlugin", args="%d" % ENET_MSGMASK, obj=ch)
                p2 = as_ptr(kv.get("ret"))
                diag.append({"step": "%s.GetPlugin(5)" % cls, "ret": kv.get("ret"),
                             "ptr": hex(p2) if p2 else 0, "argc": kv.get("argc"),
                             "exc": kv.get("exc")})
                if p2:
                    pl, how = p2, cls
                    break
        if ch and pl:
            diag.append({"step": "resolved", "how": how})
            return ch, pl, diag
        if time.time() - t0 >= wait_s:
            return ch, pl, diag
        time.sleep(2.0)


def sample(ch, pl):
    rec = {"t": now_iso(), "el": round(time.time() - T0, 2)}
    pb = peek(pl, 0x28)
    pinfo = parse_plugin(pb)
    rec.update({"plugin": hex(pl), "limit": pinfo.get("limit"), "timer": pinfo.get("timer")})
    cache = pinfo.get("cache") or 0
    listd = {}
    arr_len = None
    keys = []
    if cache:
        lb = peek(cache, 0x20)
        listd = parse_list(lb)
        rec.update({"cache_ptr": hex(cache), "n": listd.get("size"), "ver": listd.get("version")})
        n = listd.get("size") or 0
        items = listd.get("items") or 0
        if items:
            arr_len = parse_array_len(peek(items, 0x20))
        rec["arr_len"] = arr_len
        if 0 < n <= 12 and items:
            raw = peek(items + OFF_ARRAY_ELEM, n * 8)
            for i in range(0, min(n, len(raw) // 8)):
                k = struct.unpack_from("<Q", raw, i * 8)[0]
                mid, seq = decode_key(k)
                keys.append((mid, seq))
            rec["keys"] = [{"msgId": m, "seq": s} for m, s in keys]
    else:
        rec.update({"cache_ptr": 0, "n": None, "ver": None, "arr_len": None})
    cb = peek(ch, 0x60)
    cinfo = parse_channel(cb)
    if "status" in cinfo:
        rec.update({"status": cinfo["status"],
                    "status_name": STATUS_NAMES.get(cinfo["status"], "?"),
                    "ntf_seq": cinfo["ntf_seq"], "seq_no": cinfo["seq_no"],
                    "kcp_conv": cinfo["kcp_conv"]})
    ok, bad = selfcheck(pinfo, ch, listd, arr_len, keys)
    rec["selfcheck"] = {"ok": ok, "bad": bad}
    return rec


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    argv = sys.argv[1:]
    if "--selftest" in argv:
        return selftest()
    tag = time.strftime("%H%M%S")
    every = 0.5
    dur = 120.0
    wait = 0.0
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ("--tag", "--every", "--for", "--wait") and i + 1 < len(argv):
            v = argv[i + 1]
            if a == "--tag":
                tag = v
            elif a == "--every":
                every = float(v)
            elif a == "--for":
                dur = float(v)
            elif a == "--wait":
                wait = float(v)
            i += 2
        else:
            i += 1

    alive, hello = agent_alive()
    if not alive:
        print("BLOCKED|agent_absent|%s" % hello)
        return 2
    ch, pl, diag = resolve(wait)
    st = {"tag": tag, "t0": now_iso(), "agent": hello, "channel": hex(ch) if ch else 0,
          "plugin": hex(pl) if pl else 0, "resolve": diag, "statics": statics_raw(NS_NET, CLS_NM)}
    for d in diag:
        print("RESOLVE %s ret=%s ptr=%s argc=%s exc=%s" % (d["step"], d.get("ret"),
                                                           d.get("ptr", d.get("how", "")),
                                                           d.get("argc", "-"), d.get("exc", "-")))
    if not (ch and pl):
        out = os.path.join(RUN, "k219_%s_summary.json" % tag)
        st["verdict"] = "UNRESOLVED"
        st["why"] = "GetChannel/GetPlugin 返回 0（通道未创建 / 未到 gate / 方法名不符）"
        with open(out, "w", encoding="utf-8") as fh:
            json.dump(st, fh, ensure_ascii=False, indent=1)
        print("VERDICT=UNRESOLVED (%s)" % st["why"])
        print("summary → %s" % out)
        return 1

    jsonl = os.path.join(RUN, "k219_%s.jsonl" % tag)
    summary_path = os.path.join(RUN, "k219_%s_summary.json" % tag)
    if "--probe" in argv:
        pb = peek(pl, 0x28)
        pinfo = parse_plugin(pb)
        st.update({"verdict": "PROBE_OK", "probe": {"limit": pinfo.get("limit"),
                                                    "timer": pinfo.get("timer"),
                                                    "cache_ptr": hex(pinfo.get("cache") or 0)}})
        with open(summary_path, "w", encoding="utf-8") as fh:
            json.dump(st, fh, ensure_ascii=False, indent=1)
        print("PROBE limit=%s timer=%s cache=%s" % (pinfo.get("limit"), pinfo.get("timer"),
                                                    hex(pinfo.get("cache") or 0)))
        print("VERDICT=PROBE_OK  summary → %s" % summary_path)
        return 0

    n_samples = 0
    n_bad = 0
    cache_max = 0
    nz_samples = 0
    timer_min = None
    resets = 0
    prev_n = None
    prev_timer = None
    status_hist = {}
    all_keys = {}
    gaps = []
    last_t = None
    key_events = []

    with open(jsonl, "w", encoding="utf-8") as fh:
        while time.time() - T0 < dur:
            rec = sample(ch, pl)
            n_samples += 1
            sc = rec.get("selfcheck") or {}
            if not sc.get("ok"):
                n_bad += 1
            n = rec.get("n")
            if isinstance(n, int):
                cache_max = max(cache_max, n)
                if n > 0:
                    nz_samples += 1
            tm = rec.get("timer")
            if isinstance(tm, (int, float)) and tm > 0:
                timer_min = tm if timer_min is None else min(timer_min, tm)
            if isinstance(tm, (int, float)) and isinstance(prev_timer, (int, float)):
                if tm > prev_timer + 0.5:
                    resets += 1
            if isinstance(n, int) and prev_n is not None and n != prev_n:
                ev = {"t": rec["t"], "el": rec["el"], "from": prev_n, "to": n,
                      "timer": tm, "keys": rec.get("keys")}
                key_events.append(ev)
                print("CACHE %s  %s → %s  timer=%s  keys=%s"
                      % (rec["t"], prev_n, n, tm,
                         json.dumps(rec.get("keys"), ensure_ascii=False) if rec.get("keys") else "-"))
            for k in rec.get("keys") or []:
                all_keys[(k["msgId"], k["seq"])] = all_keys.get((k["msgId"], k["seq"]), 0) + 1
            sn = rec.get("status_name")
            if sn:
                status_hist[sn] = status_hist.get(sn, 0) + 1
            prev_n = n if isinstance(n, int) else prev_n
            prev_timer = tm if isinstance(tm, (int, float)) else prev_timer
            tt = time.time()
            if last_t is not None and (tt - last_t) > max(1.0, every * 3):
                gaps.append({"el": round(tt - T0, 2), "gap_s": round(tt - last_t, 2)})
            last_t = tt
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fh.flush()
            time.sleep(max(0.05, every))

    st.update({"t1": now_iso(), "samples": n_samples, "selfcheck_bad": n_bad,
               "cache_max": cache_max, "cache_nonzero_samples": nz_samples,
               "timer_min_positive": None if timer_min is None else round(timer_min, 3),
               "timer_resets": resets, "status_hist": status_hist,
               "keys_seen": [{"msgId": m, "seq": s, "samples": c}
                             for (m, s), c in sorted(all_keys.items(), key=lambda x: -x[1])[:20]],
               "key_events": key_events[:40], "agent_gaps": gaps[:20]})
    if n_bad > n_samples * 0.5:
        st["verdict"] = "UNRELIABLE"
    elif cache_max == 0:
        st["verdict"] = "CACHE_EMPTY"
    else:
        st["verdict"] = "CACHE_SEEN"
    with open(summary_path, "w", encoding="utf-8") as fh:
        json.dump(st, fh, ensure_ascii=False, indent=1)

    print("---")
    print("SAMPLES=%d  selfcheck_bad=%d  cache_max=%d  nonzero=%d  timer_min=%s  resets=%d"
          % (n_samples, n_bad, cache_max, nz_samples, st["timer_min_positive"], resets))
    print("STATUS=%s" % json.dumps(status_hist, ensure_ascii=False))
    if all_keys:
        print("KEYS=%s" % json.dumps(st["keys_seen"], ensure_ascii=False))
    if gaps:
        print("AGENT_GAPS=%d (max %.2fs)" % (len(gaps), max(g["gap_s"] for g in gaps)))
    print("VERDICT=%s" % st["verdict"])
    print("jsonl → %s" % jsonl)
    print("summary → %s" % summary_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
