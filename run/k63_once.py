# -*- coding: utf-8 -*-
"""#63 单发：不等页面，直接 scan→终判活实例→invoke 一次。用法：k63_once.py [plain|obf|self] [loopSec]"""
import json
import sys
import time
import urllib.request

BASE = "http://127.0.0.1:18781/cmd"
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


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "plain"
    loop_sec = int(sys.argv[2]) if len(sys.argv) > 2 else 30
    frame_hex = FRAMES[mode]
    flen = len(frame_hex) // 2
    ev = []
    klass = None
    kcp_klass = None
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
    kval = int(klass, 16)
    kcval = int(kcp_klass, 16)

    t1 = time.time()
    rounds = 0
    while time.time() - t1 < loop_sec:
        rounds += 1
        hits = postj({"cmd": "scanmem", "klass": klass, "limit": 4096, "maxmb": 3072}, 60).get("hits", [])
        cands = []
        for h in hits:
            try:
                b = bytes.fromhex(postj({"cmd": "peek", "addr": h, "len": 16}).get("hex", ""))
            except Exception:
                continue
            if len(b) >= 16 and int.from_bytes(b[:8], "little") == kval and int.from_bytes(b[8:16], "little") == 0:
                cands.append(h)
        inst = None
        for c in cands:
            k = postj({"cmd": "getfield", "ns": "Lens.Framework.Managers", "name": "KcpSocket",
                       "field": "m_Kcp", "obj": c}).get("value")
            if not k or k == "0x0":
                continue
            try:
                kb = bytes.fromhex(postj({"cmd": "peek", "addr": k, "len": 8}).get("hex", ""))
            except Exception:
                kb = b""
            if len(kb) >= 8 and int.from_bytes(kb[:8], "little") == kcval:
                inst = {"obj": c, "m_Kcp": k}
                break
        ev.append({"round": rounds, "t": round(time.time() - t1, 2), "hits": len(hits),
                   "cands": len(cands), "inst": inst})
        if inst:
            r1 = post({"cmd": "invoke", "ns": "Lens.Framework.Managers", "name": "KcpSocket",
                       "method": "DeserializeKcpMessage", "obj": inst["obj"],
                       "args": "hex:%s|0|%d" % (frame_hex, flen)})
            outs = []
            for _ in range(10):
                time.sleep(0.15)
                o = post({"cmd": "invout"})
                outs.append(o)
                if o.strip() and not o.strip().startswith("running") and o.strip() != "idle":
                    break
            ev.append({"ev": "invoke", "mode": mode, "obj": inst["obj"], "resp": r1, "out": outs})
            print(json.dumps({"ok": True, "mode": mode, "rounds": rounds, "ev": ev}, ensure_ascii=False))
            return
        time.sleep(0.2)
    print(json.dumps({"ok": True, "mode": mode, "rounds": rounds, "done": False, "ev": ev}, ensure_ascii=False))


if __name__ == "__main__":
    main()
