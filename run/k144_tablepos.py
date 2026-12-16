# -*- coding: utf-8 -*-
"""k144：todo #102 第一刀 —— TableMgr.GetTableOffset + m_MMapTablePos 表名清单。

用法：k144_tablepos.py [tag]
  - 等 18781 起来（游戏在跑才有）
  - 等 Assembly-CSharp 里出现 TableMgr 类（scan 命中）
  - 等 TableMgr.m_MMapTablePos 非 0（表系统初始化）
  - invoke TableMgr.GetTableOffset("td_game","") → invout 取 ret
  - peek m_MMapTablePos（Dictionary<string, Dictionary<string,int>>）→ 表名 + 每表键数 / 前几个键值
  - 对发现的表名抽 3 个复跑 GetTableOffset 做交叉核对

硬约束（本脚本内建）：
  🔴 peek 前验 8 字节对齐；单次 ≤128；脏指针直接跳过不读（判例 2026-12-04_peek-dirty-pointer-crashed-peer-process）
  🔴 只读本进程（不做任何跨进程 peek）

布局（.NET Dictionary，IL2CPP Unity 2022）：
  Dictionary: +0x10 _buckets · +0x18 _entries · +0x20 _count · +0x24 _freeList
              +0x28 _freeCount · +0x2C _version · +0x30 _comparer · +0x38 _keys · +0x40 _values
  Entry:      +0x00 hashCode(int) · +0x04 next(int) · +0x08 key(ptr) · +0x10 value(8B)
  数组:       +0x18 max_length(u32) · +0x20 起元素
  String:     +0x10 length(u32) · +0x14 UTF-16
"""
import json
import re
import sys
import time
import urllib.request

AGENT = "http://127.0.0.1:18781/cmd"
PEEK_MAX = 128
TAG = sys.argv[1] if len(sys.argv) > 1 else "k144"


def cmd_raw(**kw):
    req = urllib.request.Request(AGENT, data=json.dumps(kw).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return r.read().decode("utf-8", "replace")


def cmd(**kw):
    txt = cmd_raw(**kw)
    try:
        return json.loads(txt)
    except Exception:
        return {"ok": False, "raw": txt}


def peek(addr, n):
    n = min(int(n), PEEK_MAX)
    r = cmd(cmd="peek", addr=addr, len=n)
    hx = r.get("hex")
    if not hx:
        m = re.search(r'"hex":"([0-9a-fA-F]*)"', r.get("raw", ""))
        hx = m.group(1) if m else ""
    if not hx:
        raise RuntimeError("peek fail %s: %s" % (addr, str(r)[:160]))
    return bytes.fromhex(hx)


def u32(b, off):
    return int.from_bytes(b[off:off + 4], "little")


def u64(b, off):
    return int.from_bytes(b[off:off + 8], "little")


def plausible(p):
    return 0x10000 <= p < 0x7FFFFFFFFFFF


def read_str(p):
    """返回 (s, ln)；脏指针返回 (None, 负code)。只读对齐 + 头合法的指针。"""
    if not plausible(p) or p % 8 != 0:
        return None, -1
    try:
        h = peek(hex(p), 0x20)
    except Exception:
        return None, -2
    kl = u64(h, 0)
    mon = u64(h, 8)
    ln = u32(h, 0x10)
    if not (0x10000000 <= kl <= 0x7FFFFFFFFFFF) or mon != 0:
        return None, -3
    if not (0 < ln <= 512):
        return None, ln
    total = 0x14 + ln * 2
    buf = b""
    off = 0
    while off < total:
        n = min(PEEK_MAX, total - off)
        buf += peek(hex(p + off), n)
        off += n
    return buf[0x14:0x14 + ln * 2].decode("utf-16-le", "replace"), ln


def read_array_head(p):
    """数组对象头 → (klass, max_length)；脏指针返回 (None, -1)。"""
    if not plausible(p) or p % 8 != 0:
        return None, -1
    h = peek(hex(p), 0x20)
    kl = u64(h, 0)
    if not (0x10000000 <= kl <= 0x7FFFFFFFFFFF):
        return None, -2
    return kl, u32(h, 0x18)


def dict_head(p):
    """Dictionary 头 → dict(_entries, _count, _buckets) 或 None。"""
    if not plausible(p) or p % 8 != 0:
        return None
    h = peek(hex(p), 0x30)
    return {"entries": u64(h, 0x18), "count": u32(h, 0x20),
            "buckets": u64(h, 0x10), "version": u32(h, 0x2C)}


def dict_items(p, key_kind="str", want=30):
    """枚举 Dictionary<str,V>：返回 [(key, value_ptr/int)]。深度 1 层。"""
    d = dict_head(p)
    if not d:
        return [], {"err": "dict_head"}
    if not plausible(d["entries"]) or not (0 <= d["count"] <= 100000):
        return [], {"err": "entries/count 不合理", "head": d}
    kl, alen = read_array_head(d["entries"])
    if kl is None:
        return [], {"err": "entries 数组头不合法"}
    out = []
    n = min(d["count"], want)
    # 每条 Entry 24 B；一次读 2 条（48 B）
    for i in range(n):
        base = d["entries"] + 0x20 + i * 0x18
        try:
            e = peek(hex(base), 0x18)
        except Exception:
            break
        hc = u32(e, 0)
        nxt = u32(e, 4)
        kp = u64(e, 8)
        vp = u64(e, 0x10)
        if key_kind == "str":
            k, ln = read_str(kp)
            if k is None:
                k = "<key?>0x%x ln=%d" % (kp, ln)
        else:
            k = kp
        out.append((k, vp, hc, nxt))
    return out, {"count": d["count"], "entries": d["entries"], "arr_len": alen}


def wait_agent(limit=150):
    t0 = time.time()
    while time.time() - t0 < limit:
        try:
            r = cmd(cmd="ping")
            if r.get("ok"):
                return True
        except Exception:
            pass
        time.sleep(0.5)
    return False


def wait_class(limit=180):
    t0 = time.time()
    last = None
    while time.time() - t0 < limit:
        try:
            r = cmd(cmd="scan", keyword="TableMgr")
            tot = r.get("total", 0) if r.get("ok") else -1
            last = (tot, r)
            if tot and tot > 0:
                return r
        except Exception as e:
            last = ("ERR", str(e))
        time.sleep(1.0)
    return last


def statics_once():
    r = cmd(cmd="statics", ns="Azur.Gameplay.Core.Table", name="TableMgr")
    st = r.get("statics") or {}
    raw = r.get("raw", "")
    out = {}
    for k in ("m_MMaptream", "m_MMapTablePos", "m_LangTables", "m_tableData", "m_tableLoadReady"):
        v = st.get(k)
        if v is None:
            m = re.search(r'"%s":"([^"]*)"' % k, raw)
            v = m.group(1) if m else None
        out[k] = v
    return r, out


def inv(method, args, tries=40):
    r = cmd(cmd="invoke", ns="Azur.Gameplay.Core.Table", name="TableMgr", method=method, args=args)
    if not r.get("ok"):
        return {"invoke_err": r}
    for _ in range(tries):
        time.sleep(0.35)
        o = cmd(cmd="invout")
        raw = o.get("raw", "")
        txt = json.dumps(o, ensure_ascii=False)
        if "OK method=" in txt or "OK method=" in raw:
            return o
        if "exc" in txt and "ret_type" in txt:
            return o
    return {"timeout": True}


def main():
    rec = {"tag": TAG, "ts": time.strftime("%Y-%m-%dT%H:%M:%S")}
    print("[1] wait agent ...")
    if not wait_agent():
        print("!! agent 未起（18781 不通）")
        return
    print("    agent ok:", cmd(cmd="state"))
    print("[2] wait class TableMgr ...")
    scr = wait_class()
    print("    scan:", json.dumps(scr, ensure_ascii=False)[:400])
    rec["scan"] = scr if isinstance(scr, dict) else str(scr)

    print("[3] statics TableMgr ...")
    t0 = time.time()
    st = {}
    while time.time() - t0 < 150:
        r, st = statics_once()
        pos = st.get("m_MMapTablePos") or ""
        if pos and pos != "0x0":
            break
        time.sleep(1.0)
    print("    statics:", json.dumps(st, ensure_ascii=False))
    rec["statics"] = st

    print("[4] invoke GetTableOffset('td_game','') ...")
    o = inv("GetTableOffset", "str:td_game|str:")
    print("    ->", json.dumps(o, ensure_ascii=False)[:500])
    rec["getoffset_td_game"] = o

    pos = st.get("m_MMapTablePos")
    if pos and pos.startswith("0x") and pos != "0x0":
        addr = int(pos, 16)
        print("[5] read m_MMapTablePos @0x%x ..." % addr)
        items, meta = dict_items(addr, want=80)
        print("    meta:", json.dumps(meta, ensure_ascii=False))
        names = []
        for k, vp, hc, nxt in items:
            names.append(k)
            inner = None
            if plausible(vp) and vp % 8 == 0:
                try:
                    ii, im = dict_items(vp, want=6)
                    inner = {"count": im.get("count"), "head": ii}
                except Exception as e:
                    inner = {"err": str(e)}
            print("    TABLE %r -> %s" % (k, json.dumps(inner, ensure_ascii=False)[:300]))
        rec["tables"] = [{"name": k, "ptr": hex(vp)} for k, vp, _, _ in items]
        # 交叉核对：抽 3 个表名复跑 GetTableOffset
        cross = []
        for nm in names[:3]:
            o2 = inv("GetTableOffset", "str:%s|str:" % nm)
            cross.append({"table": nm, "ret": o2})
            print("    cross %r -> %s" % (nm, json.dumps(o2, ensure_ascii=False)[:300]))
        rec["cross"] = cross
    else:
        print("    !! m_MMapTablePos 未取到 / 为 0")

    out = "D:/Mau/WorkSpace/azupro/raw/azupro/run/%s_tablepos.json" % TAG
    with open(out, "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False, indent=1)
    print("[saved]", out)


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    main()
