# -*- coding: utf-8 -*-
"""k152：只读 MMapEncrypter 的静态字段区，取 s_AesKey / s_AesIv（#102 离线解容器前置）。

链：scan keyword=MMapEncrypter → klass ptr → peek(klass+0xB8) = static_fields
    → +0x00 = s_AesKey(byte[]) · +0x08 = s_AesIv(byte[]) · +0x10 = EncryptKeysPath(string)
    → 数组：+0x18 max_length(u64) · +0x20 data
用法：py-run workspace:azupro/raw/azupro/run/k152_aeskeys.py
判据：s_AesKey 32 B / s_AesIv 16 B 打印十六进制（零盲 peek，只走托管字段指针）。
"""
import json
import os
import re
import sys
import urllib.request

AGENT = "http://127.0.0.1:18781/cmd"
RUN = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(RUN, "k152_result.json")
REC = {"steps": []}


def post(obj, timeout=25.0):
    data = json.dumps(obj).encode("utf-8")
    req = urllib.request.Request(AGENT, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read().decode("utf-8", "replace")
    try:
        return json.loads(body)
    except Exception:
        return {"ok": False, "raw": body[:400]}


def log(k, v):
    REC["steps"].append({k: v})
    print("[%s] %s" % (k, json.dumps(v, ensure_ascii=False)[:400]), flush=True)


def peek(addr, n):
    n = min(int(n), 128)
    if addr % 8 != 0:
        raise RuntimeError("unaligned peek 0x%x" % addr)
    r = post({"cmd": "peek", "addr": hex(addr), "len": str(n)})
    hx = r.get("hex")
    if not hx:
        m = re.search(r'"hex":"([0-9a-fA-F]*)"', str(r.get("raw", "")))
        hx = m.group(1) if m else ""
    if not hx:
        raise RuntimeError("peek fail 0x%x: %s" % (addr, str(r)[:160]))
    return bytes.fromhex(hx)


def u64(b, off=0):
    return int.from_bytes(b[off:off + 8], "little")


def plausible(p):
    return 0x10000 <= p < 0x7FFFFFFFFFFF


def read_array(p, want=None):
    if not plausible(p):
        return {"ptr": hex(p) if p else "0", "err": "not plausible"}
    head = peek(p, 0x20)
    n = u64(head, 0x18)
    info = {"ptr": hex(p), "len": n}
    if n > 0x10000:
        info["err"] = "len too big"
        return info
    chunk = peek(p + 0x20, min(128, max(8, (n + 7) // 8 * 8)))
    info["hex"] = chunk[:n].hex()
    return info


def main():
    if post({"cmd": "ping"}).get("ok") is False:
        print("agent 未就绪")
        return 2
    r = post({"cmd": "scan", "keyword": "MMapEncrypter"}, timeout=40.0)
    items = r.get("items") or []
    log("scan", {"total": r.get("total"), "got": len(items)})
    klass = None
    for it in items:
        s = json.dumps(it, ensure_ascii=False)
        if "MMapEncrypter" in s:
            log("scan_item", it)
            try:
                klass = int(str(it.get("ptr", "0")), 16)
            except Exception:
                klass = None
            if klass:
                break
    if not klass:
        log("ERR", "MMapEncrypter klass 未命中")
        json.dump(REC, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        return 3
    sf = u64(peek(klass + 0xB8, 8))
    log("klass", {"klass": hex(klass), "static_fields": hex(sf)})
    if not plausible(sf):
        log("ERR", "static_fields 不可用")
        return 3
    fields = peek(sf, 0x18)
    key_p = u64(fields, 0x0)
    iv_p = u64(fields, 0x8)
    path_p = u64(fields, 0x10)
    log("fields", {"s_AesKey": hex(key_p), "s_AesIv": hex(iv_p), "EncryptKeysPath": hex(path_p)})
    if plausible(key_p):
        log("s_AesKey", read_array(key_p, 32))
    if plausible(iv_p):
        log("s_AesIv", read_array(iv_p, 16))
    if plausible(path_p):
        try:
            b = peek(path_p, 0x18 + 2 * 80)
            ln = int.from_bytes(b[0x10:0x14], "little", signed=True)
            if 0 <= ln <= 200:
                log("EncryptKeysPath", b[0x14:0x14 + 2 * ln].decode("utf-16-le", "replace"))
        except Exception as e:
            log("EncryptKeysPath_err", str(e)[:120])
    json.dump(REC, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("saved", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
