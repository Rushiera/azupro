# -*- coding: utf-8 -*-
"""tmp_xform_chain：沿 Transform 父链向上读 GameObject 名字（观测 UI 层级）。
用法：py-run WorkSpace:tools/CatTemp/tmp_xform_chain.py 0x<transform> [层数=12]
判据：每行 = 层级 + 名字；用于给「按钮/面板」定位可操作对象。
"""
import json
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


def kv(out):
    d = {}
    for tok in out.split():
        if "=" in tok:
            k, v = tok.split("=", 1)
            d.setdefault(k, v)
    return d


def sval(out):
    d = kv(out)
    ret = d.get("ret", "")
    if ret.startswith("0x") and int(ret, 16):
        return read_str(int(ret, 16))
    return None


if __name__ == "__main__":
    cur = int(sys.argv[1], 16) if len(sys.argv) > 1 else 0
    depth = int(sys.argv[2]) if len(sys.argv) > 2 else 12
    for lv in range(depth):
        if not cur:
            break
        name = sval(invoke("UnityEngine", "Object", "get_name", "", cur))
        print("L%-2d %x name=%s" % (lv, cur, ascii(name)))
        out = invoke("UnityEngine", "Transform", "get_parent", "", cur)
        d = kv(out)
        ret = d.get("ret", "")
        nxt = int(ret, 16) if ret.startswith("0x") and int(ret, 16) else 0
        if nxt == cur:
            break
        cur = nxt
