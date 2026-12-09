# -*- coding: utf-8 -*-
"""tmp_children：列 Transform 的直接子节点名字（观测 UI 树一层）。
用法：py-run WorkSpace:tools/CatTemp/tmp_children.py 0x<transform> [最多=40]
判据：每行 = index + 子 transform 指针 + GameObject 名（含未激活对象——FindObjectsOfType 看不到它们）。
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


def ival(out):
    d = kv(out)
    ret = d.get("ret", "")
    if ret.startswith("0x"):
        return int(ret, 16)
    try:
        return int(ret)
    except Exception:
        return 0


if __name__ == "__main__":
    tr = int(sys.argv[1], 16)
    cap = int(sys.argv[2]) if len(sys.argv) > 2 else 40
    n = ival(invoke("UnityEngine", "Transform", "get_childCount", "", tr))
    print("root=%x childCount=%d" % (tr, n))
    for i in range(min(n, cap)):
        out = invoke("UnityEngine", "Transform", "GetChild", str(i), tr)
        d = kv(out)
        ret = d.get("ret", "")
        child = int(ret, 16) if ret.startswith("0x") and int(ret, 16) else 0
        name = None
        if child:
            d2 = kv(invoke("UnityEngine", "Object", "get_name", "", child))
            ret2 = d2.get("ret", "")
            if ret2.startswith("0x") and int(ret2, 16):
                name = read_str(int(ret2, 16))
        print("  [%d] %x name=%s" % (i, child, ascii(name)))
