# -*- coding: utf-8 -*-
"""#63 多帧实验：窗口内抓活实例 → 依次喂 plain / sign / self 三种 1001 帧 → 每次抓客户端日志新行。

用法：k63_multi.py [loopSec]
判据：客户端日志 `协议 1001 解析失败` / `UnPackPacket failed` / 正常推进之间的差异。
"""
import json
import sys
import time
import urllib.request

BASE = "http://127.0.0.1:18781/cmd"
LOG = r"C:\Users\e-hen\AppData\LocalLow\YostarJP\AzurPromiliaJP\Player.log"

SELF_HEX = (
    "0000009d0003e9234523402525647354485e2a262a266661736e63500c0e0c0e2c3520090707084b324b3f41097d69555d561a6e085a13620b134b"
    "1c414271267626744445111513441227712256534504046a307332570717104138470a065e01122b7a107977130d0a1d1867140a69767065641b6e13"
    "0f76212a000515114b256f1dd8506b23172174177e6f123838364b794e430414140665550e0a"
)


def frame(msg_id, body):
    tail = b"\x00" * 18
    inner = bytes([0]) + msg_id.to_bytes(2, "big") + tail + body
    ln = 4 + len(inner)
    if ln < 25:
        inner += b"\x00" * (25 - ln)
    return (4 + len(inner)).to_bytes(4, "big") + inner


def sc_login_body(with_sign=False):
    b = b"\x0a\x05" + b"10001"
    b += b"\x10" + bytes([0x91, 0x4e])
    b += b"\x1a\x0b" + b"local-token"
    b += b"\x20" + bytes([0x91, 0x4e])
    if with_sign:
        b += b"\x2a\x0a" + b"local-sign"
    return b


FRAMES = [
    ("plain", frame(1001, sc_login_body(False)).hex()),
    ("sign", frame(1001, sc_login_body(True)).hex()),
    ("self", SELF_HEX),
]


def post(obj, tmo=30):
    data = json.dumps(obj).encode()
    req = urllib.request.Request(BASE, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=tmo) as r:
        return r.read().decode("utf-8", "replace")


def postj(obj, tmo=30):
    try:
        return json.loads(post(obj, tmo))
    except Exception:
        return {}


def read_lines():
    with open(LOG, "r", encoding="utf-8", errors="replace") as f:
        return f.readlines()


def new_hits(n0, pats=("1001", "UnPackPacket", "Kcp", "Exception", "解析")):
    lines = read_lines()
    out = []
    for i in range(n0, len(lines)):
        s = lines[i].rstrip()[:220]
        if any(p in s for p in pats):
            out.append({"line": i + 1, "s": s})
    return out, len(lines)


def main():
    loop_sec = int(sys.argv[1]) if len(sys.argv) > 1 else 70
    ev = []
    # 等 page：Player.log 每次启动重置 → 判据 =「含 page行 且总行数 ≥ 800」（不用「新行」，本轮踩过）
    start = len(read_lines())
    t0 = time.time()
    seen = False
    while time.time() - t0 < 70:
        lines = read_lines()
        if len(lines) >= 800 and any("pagePlatformLogin" in x for x in lines):
            seen = True
            break
        time.sleep(0.3)
    ev.append({"ev": "page", "ok": seen, "t": round(time.time() - t0, 2), "lines0": start, "lines": len(read_lines())})
    if not seen:
        print(json.dumps({"ok": False, "ev": ev}, ensure_ascii=False))
        return
    klass = kcp_klass = None
    for it in postj({"cmd": "scan", "keyword": "KcpSocket"}).get("items", []):
        if it.get("cls") == "Lens.Framework.Managers.KcpSocket":
            klass = it["ptr"]
    for it in postj({"cmd": "scan", "keyword": "kcp2k"}).get("items", []):
        if it.get("cls") == "kcp2k.Kcp":
            kcp_klass = it["ptr"]
    if not klass or not kcp_klass:
        ev.append({"ev": "no_klass", "sock": klass, "kcp": kcp_klass})
        print(json.dumps({"ok": False, "ev": ev}, ensure_ascii=False))
        return
    kval, kcval = int(klass, 16), int(kcp_klass, 16)
    ev.append({"ev": "klass", "sock": klass, "kcp": kcp_klass})

    t1 = time.time()
    inst = None
    while time.time() - t1 < loop_sec and not inst:
        hits = postj({"cmd": "scanmem", "klass": klass, "limit": 4096, "maxmb": 3072}, 60).get("hits", [])
        heap = [h for h in hits if int(h, 16) >= 0x1_0000_0000]
        for c in heap:
            try:
                b = bytes.fromhex(postj({"cmd": "peek", "addr": c, "len": 16}).get("hex", ""))
            except Exception:
                continue
            if len(b) < 16 or int.from_bytes(b[:8], "little") != kval or int.from_bytes(b[8:16], "little") != 0:
                continue
            k = postj({"cmd": "getfield", "ns": "Lens.Framework.Managers", "name": "KcpSocket",
                       "field": "m_Kcp", "obj": c}).get("value")
            if not k or k == "0x0":
                continue
            try:
                kb = bytes.fromhex(postj({"cmd": "peek", "addr": k, "len": 8}).get("hex", ""))
            except Exception:
                kb = b""
            if len(kb) >= 8 and int.from_bytes(kb[:8], "little") == kcval:
                inst = c
                break
        if not inst:
            time.sleep(0.15)
    ev.append({"ev": "inst", "obj": inst, "t": round(time.time() - t1, 2)})
    if not inst:
        print(json.dumps({"ok": True, "ev": ev, "done": False}, ensure_ascii=False))
        return

    n0 = len(read_lines())
    for name, hexs in FRAMES:
        r = post({"cmd": "invoke", "ns": "Lens.Framework.Managers", "name": "KcpSocket",
                  "method": "DeserializeKcpMessage", "obj": inst,
                  "args": "hex:%s|0|%d" % (hexs, len(hexs) // 2)})
        out = ""
        for _ in range(10):
            time.sleep(0.15)
            out = post({"cmd": "invout"})
            if out.strip() and not out.strip().startswith("running") and out.strip() != "idle":
                break
        time.sleep(0.6)
        hits, n1 = new_hits(n0)
        ev.append({"ev": "try", "frame": name, "len": len(hexs) // 2, "resp": r, "out": out,
                   "log": hits[-6:], "new": n1 - n0})
        n0 = n1
    print(json.dumps({"ok": True, "inst": inst, "ev": ev}, ensure_ascii=False))


if __name__ == "__main__":
    main()
