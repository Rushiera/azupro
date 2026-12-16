# -*- coding: utf-8 -*-
"""msgcat.py —— 协议目录 + 一轮日志时间线（「不靠截图看现场」的第一入口）。

为什么存在：本机视觉面不可靠（游戏窗口抢不到前台，截图截到桌面）。
判据必须能从日志与代码读出来——本工具把 `LurukaPS-coverage.json`（1021 条
id / name / req / rsp / desc）落成一张表，并把 gate jsonl 转成可读时间线：

    HH:MM:SS.mmm  IN  11073  CSProtoWorldMapSync  ... 116B  SwimingStart|...
    HH:MM:SS.mmm  OUT 503    CSProtoPing          13B
    HH:MM:SS.mmm  EV  listen account=10001 ...

判据（可复跑）：
  ① `--stat` 的「未命名 id 数」= 客户端用了但我们还没登记的消息面（0 = 目录覆盖当前流量）
  ② `--timeline` 的行序 == jsonl 行序（同一轮同一真相源）
  ③ 每条 IN 行都带名字或显式 `(未登记)`，不静默

用法：
  py-run workspace:azupro/raw/azupro/run/msgcat.py --build
  py-run workspace:azupro/raw/azupro/run/msgcat.py 11073
  py-run workspace:azupro/raw/azupro/run/msgcat.py --grep challenge
  py-run workspace:azupro/raw/azupro/run/msgcat.py --timeline run/gate_k170_account2.jsonl
  py-run workspace:azupro/raw/azupro/run/msgcat.py --stat run/gate_k170_account2.jsonl
  py-run workspace:azupro/raw/azupro/run/msgcat.py --timeline <log> --only 11073,503 --ev gcm_open_ok
"""
import json
import os
import sys

RUN = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.abspath(os.path.join(RUN, "..", "raw", "external", "LurukaPS-coverage.json"))
CAT = os.path.join(RUN, "msgcat.json")

IN_EV = {"gcm_open_ok", "gcm_open_fail", "tcp_data", "udp", "udp_unknown", "ack_sent"}
OUT_EV = {"gcm_sent", "worldmap_sent", "scenemode_sent", "wm_pre_sent", "wm_checkpoint_sent",
          "wm_battle_sent", "wm_keep_sent", "udp_login_reply", "tcp_ack_sent"}

_cache = None


def build():
    """从覆盖表重建 run/msgcat.json（id → {name,req,rsp,desc,status}）。"""
    with open(SRC, encoding="utf-8") as f:
        rows = json.load(f)
    out = {}
    for r in rows:
        mid = r.get("id")
        if isinstance(mid, int):
            out[str(mid)] = {"name": r.get("name") or "", "req": r.get("req") or "",
                             "rsp": r.get("rsp") or "", "desc": r.get("desc") or "",
                             "status": r.get("status") or ""}
    with open(CAT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, indent=0, sort_keys=True)
        f.write("\n")
    return out


def cat():
    """表缓存（缺失则即时重建——表是派生数据，丢了可重扫）。"""
    global _cache
    if _cache is None:
        try:
            with open(CAT, encoding="utf-8") as f:
                _cache = json.load(f)
        except Exception:
            _cache = build()
    return _cache


def name(mid):
    """msgId → 协议名（未登记返回 None；目录不可读也不能拖垮调用方）。"""
    if not isinstance(mid, int):
        return None
    try:
        e = cat().get(str(mid))
    except Exception:  # noqa: BLE001
        return None
    return (e or {}).get("name") or None


def rsp(mid):
    """msgId → 应答类型（覆盖表里的 rsp 字段，如 `cs.ProtoNullRsp`）。"""
    try:
        e = cat().get(str(mid)) or {}
    except Exception:  # noqa: BLE001
        return None
    return e.get("rsp") or None


def is_null_rsp(mid):
    """这条消息的合法应答是不是「空体」（ProtoNullRsp）——决定 gate 该不该回空帧。

    判据来源：`LurukaPS-coverage.json` 的 rsp 字段（派生数据，改了表即改行为）。
    为什么需要：客户端一秒能发 33 次 9132，合法应答是空体；不回会被判超时。
    """
    r = rsp(mid)
    return bool(r) and r.endswith("ProtoNullRsp")


def _ascii_of(payload_hex):
    """从 hex 体里抽可读 ASCII 段（≥4 字符），最多 3 段——用于一眼看出 'SwimingStart' 这类词。"""
    try:
        b = bytes.fromhex(payload_hex or "")
    except ValueError:
        return ""
    out, cur = [], bytearray()
    for c in b:
        if 32 <= c < 127:
            cur.append(c)
        else:
            if len(cur) >= 4:
                out.append(cur.decode("ascii", "replace"))
            cur = bytearray()
    if len(cur) >= 4:
        out.append(cur.decode("ascii", "replace"))
    return "|".join(out[:3])


def _rows(path):
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except ValueError:
                yield {"ev": "BAD_LINE", "raw": line[:80]}


def timeline(path, only=None, evs=None):
    """按 jsonl 行序输出时间线（IN/OUT/EV），名字缺则显式 (未登记)。"""
    n = 0
    for r in _rows(path):
        ev = r.get("ev") or "?"
        if evs and ev not in evs:
            continue
        t = (r.get("t") or "")[11:23]
        if ev in IN_EV or ev in OUT_EV:
            if ev == "tcp_ack_sent":
                for s in r.get("sent") or []:
                    mid = s.get("msgId")
                    if only and mid not in only:
                        continue
                    print("%s OUT %-5s %-34s %4dB  order=%s" % (
                        t, mid, name(mid) or "(未登记)", s.get("body_len") or 0,
                        r.get("order")))
                    n += 1
                continue
            mid = r.get("msgId")
            if only and mid not in only:
                continue
            d = "IN " if ev in IN_EV else "OUT"
            body = r.get("body") or ""
            extra = _ascii_of(body)
            print("%s %s %-5s %-34s %4dB %s%s" % (
                t, d, mid, name(mid) or "(未登记)", r.get("body_len") or 0,
                (r.get("err") or ""), ("  «" + extra + "»") if extra else ""))
            n += 1
        else:
            if only or evs:
                continue
            brief = {k: v for k, v in r.items() if k not in ("t", "ev", "server_pub", "hex", "body")}
            print("%s EV  %-16s %s" % (t, ev, json.dumps(brief, ensure_ascii=False)[:180]))
            n += 1
    return n


def stat(path):
    """按 msgId 汇总 IN/OUT 计数 + 名字 + 未登记集合（目录覆盖度判据）。"""
    inn, out, unknown = {}, {}, set()
    for r in _rows(path):
        ev = r.get("ev") or ""
        if ev in ("gcm_open_ok", "gcm_open_fail", "tcp_data", "udp"):
            mid = r.get("msgId")
            inn[mid] = inn.get(mid, 0) + 1
            if name(mid) is None:
                unknown.add(mid)
        elif ev in ("gcm_sent",):
            mid = r.get("msgId")
            out[mid] = out.get(mid, 0) + 1
        elif ev == "tcp_ack_sent":
            for s in r.get("sent") or []:
                mid = s.get("msgId")
                out[mid] = out.get(mid, 0) + 1
    print("%-6s %-34s %-6s %-6s %s" % ("id", "name", "IN", "OUT", "desc"))
    for mid in sorted(set(inn) | set(out), key=lambda x: (x is None, x)):
        e = cat().get(str(mid)) or {}
        print("%-6s %-34s %-6s %-6s %s" % (mid, e.get("name") or "(未登记)",
                                           inn.get(mid, ""), out.get(mid, ""), (e.get("desc") or "")[:28]))
    print("\nIN 独立 id=%d · OUT 独立 id=%d · 未命名 id=%d %s"
          % (len(inn), len(out), len(unknown), sorted(unknown)))
    return 0


def main(argv):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    if not argv:
        print(__doc__)
        return 0
    if argv[0] == "--build":
        out = build()
        print("OK|msgcat.json|%d 条" % len(out))
        return 0
    if argv[0] == "--grep":
        kw = (argv[1] if len(argv) > 1 else "").lower()
        for mid, e in sorted(cat().items(), key=lambda kv: int(kv[0])):
            hay = ("%s %s %s %s" % (e.get("name"), e.get("req"), e.get("rsp"), e.get("desc"))).lower()
            if kw and kw in hay:
                print("%-6s %-36s %-8s %s" % (mid, e.get("name"), e.get("status"), (e.get("desc") or "")[:40]))
        return 0
    if argv[0] == "--timeline":
        if len(argv) < 2:
            print("ERR|need_log_path")
            return 2
        only = None
        evs = None
        for i, a in enumerate(argv):
            if a == "--only" and i + 1 < len(argv):
                only = {int(x) for x in argv[i + 1].split(",") if x.strip().isdigit()}
            if a == "--ev" and i + 1 < len(argv):
                evs = set(argv[i + 1].split(","))
        n = timeline(os.path.abspath(argv[1]), only, evs)
        print("\n[lines=%d]" % n)
        return 0
    if argv[0] == "--stat":
        if len(argv) < 2:
            print("ERR|need_log_path")
            return 2
        return stat(os.path.abspath(argv[1]))
    mid = argv[0]
    if mid.isdigit():
        e = cat().get(mid)
        if not e:
            print("(未登记) %s" % mid)
            return 1
        print(json.dumps({mid: e}, ensure_ascii=False, indent=2))
        return 0
    print(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
