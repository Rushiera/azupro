# -*- coding: utf-8 -*-
"""tmp_tmp_texts：枚举 TMPro.TextMeshProUGUI 实例并读 get_text()（观测面：UI 文本直读）。
用法：py-run WorkSpace:tools/CatTemp/tmp_tmp_texts.py [arrayHex] [--filter 子串]
判据：每行 = 实例地址 + get_text 返回值（UTF-16 解码）；命中即 UI 上真实文本。
"""
import json
import struct
import sys
import time
import urllib.request

AGENT = "http://127.0.0.1:18781/cmd"


def cmd(obj, timeout=20):
    req = urllib.request.Request(
        AGENT,
        data=json.dumps(obj).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read().decode("utf-8", "replace")
    try:
        return json.loads(body)
    except Exception:
        return body


def peek(addr, ln):
    j = cmd({"cmd": "peek", "addr": hex(addr), "len": ln})
    if not isinstance(j, dict):
        return b""
    return bytes.fromhex(j["hex"]) if j.get("ok") else b""


def read_str(addr):
    b = peek(addr + 0x10, 256)
    if len(b) < 4:
        return None
    n = int.from_bytes(b[0:4], "little")
    if n > 120:
        n = 120
    return b[4:4 + n * 2].decode("utf-16-le", errors="replace")


def invoke(ns, name, method, args="", obj=None):
    body = {"cmd": "invoke", "ns": ns, "name": name, "method": method, "args": args}
    if obj:
        body["obj"] = hex(obj)
    cmd(body)
    for _ in range(80):
        time.sleep(0.03)
        out = cmd({"cmd": "invout"})
        if isinstance(out, str) and out not in ("running", "idle", "started"):
            return out
    return "timeout"


def parse_kv(out):
    kv = {}
    for tok in out.split():
        if "=" in tok:
            k, v = tok.split("=", 1)
            kv.setdefault(k, v)
    return kv


if __name__ == "__main__":
    argv = sys.argv[1:]
    arr = 0
    filt = ""
    i = 0
    while i < len(argv):
        if argv[i] == "--filter" and i + 1 < len(argv):
            filt = argv[i + 1]
            i += 2
        else:
            arr = int(argv[i], 16)
            i += 1
    if not arr:
        print("ERR need array hex")
        sys.exit(1)
    h = peek(arr, 0x20)
    n = struct.unpack("<Q", h[0x18:0x20])[0]
    print("array=%x len=%d" % (arr, n))
    elems = b""
    off = 0
    while off < n * 8:
        chunk = min(256, n * 8 - off)
        part = peek(arr + 0x20 + off, chunk)
        if not part:
            break
        elems += part
        off += len(part)
    if len(elems) < n * 8:
        print("ERR elem_read_short got=%d want=%d" % (len(elems), n * 8))
        sys.exit(2)
    ptrs = [struct.unpack("<Q", elems[k * 8:(k + 1) * 8])[0] for k in range(n)]
    hits = 0
    for p in ptrs:
        out = invoke("TMPro", "TMP_Text", "get_text", "", p)
        kv = parse_kv(out)
        ret = kv.get("ret", "")
        val = None
        if ret.startswith("0x") and int(ret, 16) != 0:
            val = read_str(int(ret, 16))
        if val is None and "exc" in kv and kv.get("exc") != "0x0":
            val = None
        line = "%x -> %s" % (p, ascii(val))
        if filt and (val is None or filt not in val):
            continue
        hits += 1
        print(line)
    print("HITS=%d / %d" % (hits, n))
