# -*- coding: utf-8 -*-
"""#63 以 gate 事件为触发：等 gate 收到 5001（=到 gate）→ scan → 抓活实例 → 直喂一帧 → 观察 20 s。

用法：k63_gate.py <gateLog> [frame=plain|obf|self] [afterSec]
理由：`pagePlatformLogin` 行判据会在旧日志上误通过（本轮实测把 scan 打早 → 游戏退出）；
      gate 日志的 5001 事件是「已到 gate」的可观测事实，等价于窗口开启。
"""
import json
import os
import sys
import time
import urllib.request

BASE = "http://127.0.0.1:18781/cmd"
LOG = r"C:\Users\e-hen\AppData\LocalLow\YostarJP\AzurPromiliaJP\Player.log"
FRAMES = {
    "plain": "000000330003e90000000000000000000000000000000000000a05313030303110914e1a0b6c6f63616c2d746f6b656e20914e",
    "obf": "000000330003e92a235733726466643637572423265e2a262a4a26101474765474f73a632f324a37364f0e314c2b404a44e21a",
    "self": (
        "0000009d0003e9234523402525647354485e2a262a266661736e63500c0e0c0e2c3520090707084b324b3f41097d69555d561a6e085a13620b134b"
        "1c414271267626744445111513441227712256534504046a307332570717104138470a065e01122b7a107977130d0a1d1867140a69767065641b6e13"
        "0f76212a000515114b256f1dd8506b23172174177e6f123838364b794e430414140665550e0a"
    ),
}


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


def read_lines(p):
    with open(p, "r", encoding="utf-8", errors="replace") as f:
        return f.readlines()


def main():
    gate = sys.argv[1]
    mode = sys.argv[2] if len(sys.argv) > 2 else "self"
    after = int(sys.argv[3]) if len(sys.argv) > 3 else 20
    fhex = FRAMES[mode]
    flen = len(fhex) // 2
    ev = []

    # 1) 等 gate 出现 5001 / udp（本次调用之后）
    g0 = len(read_lines(gate))
    t0 = time.time()
    hit = False
    while time.time() - t0 < 65:
        gl = read_lines(gate)
        for i in range(g0, len(gl)):
            if '"msgId": 5001' in gl[i] or '"ev": "udp"' in gl[i]:
                ev.append({"ev": "gate", "t": round(time.time() - t0, 2), "line": i + 1,
                           "s": gl[i].strip()[:120]})
                hit = True
                break
        if hit:
            break
        time.sleep(0.2)
    ev.append({"ev": "gate_seen", "ok": hit})
    if not hit:
        print(json.dumps({"ok": False, "ev": ev}, ensure_ascii=False))
        return

    # 2) scan + 抓活实例
    klass = kcp_klass = None
    for it in postj({"cmd": "scan", "keyword": "KcpSocket"}).get("items", []):
        if it.get("cls") == "Lens.Framework.Managers.KcpSocket":
            klass = it["ptr"]
    for it in postj({"cmd": "scan", "keyword": "kcp2k"}).get("items", []):
        if it.get("cls") == "kcp2k.Kcp":
            kcp_klass = it["ptr"]
    ev.append({"ev": "klass", "sock": klass, "kcp": kcp_klass})
    if not klass or not kcp_klass:
        print(json.dumps({"ok": False, "ev": ev}, ensure_ascii=False))
        return
    kval, kcval = int(klass, 16), int(kcp_klass, 16)

    inst = None
    t1 = time.time()
    while time.time() - t1 < 18 and not inst:
        hits = postj({"cmd": "scanmem", "klass": klass, "limit": 4096, "maxmb": 3072}, 60).get("hits", [])
        for h in [x for x in hits if int(x, 16) >= 0x1_0000_0000]:
            try:
                b = bytes.fromhex(postj({"cmd": "peek", "addr": h, "len": 16}).get("hex", ""))
            except Exception:
                continue
            if len(b) < 16 or int.from_bytes(b[:8], "little") != kval or int.from_bytes(b[8:16], "little") != 0:
                continue
            k = postj({"cmd": "getfield", "ns": "Lens.Framework.Managers", "name": "KcpSocket",
                       "field": "m_Kcp", "obj": h}).get("value")
            if not k or k == "0x0":
                continue
            try:
                kb = bytes.fromhex(postj({"cmd": "peek", "addr": k, "len": 8}).get("hex", ""))
            except Exception:
                kb = b""
            if len(kb) >= 8 and int.from_bytes(kb[:8], "little") == kcval:
                inst = h
                break
        if not inst:
            time.sleep(0.15)
    ev.append({"ev": "inst", "obj": inst, "t": round(time.time() - t1, 2)})
    if not inst:
        print(json.dumps({"ok": True, "ev": ev, "done": False}, ensure_ascii=False))
        return

    # 3) 直喂 + 观察
    n0 = len(read_lines(LOG))
    resp = post({"cmd": "invoke", "ns": "Lens.Framework.Managers", "name": "KcpSocket",
                 "method": "DeserializeKcpMessage", "obj": inst,
                 "args": "hex:%s|0|%d" % (fhex, flen)})
    out = ""
    for _ in range(10):
        time.sleep(0.15)
        out = post({"cmd": "invout"})
        if out.strip() and not out.strip().startswith("running") and out.strip() != "idle":
            break
    ev.append({"ev": "invoke", "mode": mode, "len": flen, "resp": resp, "out": out})

    time.sleep(after)
    lines = read_lines(LOG)
    pats = ("1001", "Kcp", "登录", "timeout", "EnterGame", "Exception", "error", "Error")
    ev.append({"ev": "after", "sec": after, "new": len(lines) - n0,
               "hits": [{"l": i + 1, "s": lines[i].rstrip()[:200]} for i in range(n0, len(lines))
                        if any(p in lines[i] for p in pats)][-12:]})
    print(json.dumps({"ok": True, "inst": inst, "ev": ev}, ensure_ascii=False))


if __name__ == "__main__":
    main()
