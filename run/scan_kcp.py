# -*- coding: utf-8 -*-
"""#63 前置②：scan KcpSocket → scanmem → 对象头过滤（首 8=klass 且次 8=monitor 0）→ 读 m_Kcp/m_Conv。

用法：scan_kcp.py [klass_hex]
输出：JSON（klass / total_hits / candidates / live）
筛选两段：
  ① peek 前 16 B：首 8 == klass 且次 8 == 0（对象头过滤，去掉 .data 句柄表假阳性）
  ② getfield m_Kcp != 0x0（活实例；KCP 对象已建）
"""
import json
import sys
import urllib.request

BASE = "http://127.0.0.1:18781/cmd"


def post(obj, tmo=60):
    data = json.dumps(obj).encode()
    req = urllib.request.Request(BASE, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=tmo) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def main():
    klass = sys.argv[1] if len(sys.argv) > 1 else None
    if not klass:
        s = post({"cmd": "scan", "keyword": "KcpSocket"})
        for it in s.get("items", []):
            if it.get("cls") == "Lens.Framework.Managers.KcpSocket":
                klass = it["ptr"]
    if not klass:
        print(json.dumps({"ok": False, "err": "klass_not_found"}))
        return
    kval = int(klass, 16)
    sm = post({"cmd": "scanmem", "klass": klass, "limit": 4096, "maxmb": 3072})
    hits = sm.get("hits", [])
    cands = []
    for h in hits:
        try:
            p = post({"cmd": "peek", "addr": h, "len": 16})
            b = bytes.fromhex(p.get("hex", ""))
        except Exception:
            continue
        if len(b) < 16:
            continue
        first = int.from_bytes(b[:8], "little")
        second = int.from_bytes(b[8:16], "little")
        if first == kval and second == 0:
            cands.append(h)
    live = []
    for h in cands:
        try:
            k = post({"cmd": "getfield", "ns": "Lens.Framework.Managers", "name": "KcpSocket",
                      "field": "m_Kcp", "obj": h}).get("value")
            cv = post({"cmd": "getfield", "ns": "Lens.Framework.Managers", "name": "KcpSocket",
                       "field": "m_Conv", "obj": h}).get("value")
        except Exception as e:
            live.append({"obj": h, "err": str(e)})
            continue
        rec = {"obj": h, "m_Kcp": k, "m_Conv": cv}
        if k and k != "0x0":
            live.append(rec)
        else:
            cands_dropped = rec
            _ = cands_dropped
    print(json.dumps({"ok": True, "klass": klass, "total_hits": len(hits),
                      "objhdr_pass": cands, "live": live}, ensure_ascii=False))


if __name__ == "__main__":
    main()
