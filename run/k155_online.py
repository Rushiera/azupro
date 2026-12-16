# -*- coding: utf-8 -*-
"""k155_online：读 AzurWorld 的 OnlineMode / IsMulitPlayerOnlineMode（#105 机器判据）。

链路：invoke get_Instance → invout（按 method 名配对，避开共享单槽串位）→ invoke get_OnlineMode(obj)
→ invout → 值取回执 `hdr=` 的 +0x10 四字节（v16_qb1 起 boxed 值在 +16），并 peek 复核。

用法：py-run workspace:azupro/raw/azupro/run/k155_online.py
退出码：0 = 读到；1 = 失败
"""
import json
import re
import sys
import time
import urllib.request

AGENT = "http://127.0.0.1:18781/cmd"
NS = "Lens.Gameplay.Modules.Azur"


def raw(**kw):
    req = urllib.request.Request(AGENT, data=json.dumps(kw).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode("utf-8", "replace")


def invoke_wait(method, **kw):
    for _ in range(3):
        try:
            raw(cmd="invout")
        except Exception:
            pass
        raw(cmd="invoke", method=method, **kw)
        for _ in range(400):
            t = raw(cmd="invout")
            if t.startswith("OK ") and ("method=%s " % method) in t:
                return t
            if t.startswith("ERR"):
                return t
            time.sleep(0.02)
    return "TIMEOUT"


def token(txt, key):
    for tok in txt.split():
        if tok.startswith(key + "="):
            return tok[len(key) + 1:]
    return ""


def addr(txt):
    try:
        return int(token(txt, "ret"), 16)
    except Exception:
        return 0


def hdr_i32(txt):
    h = token(txt, "hdr")
    try:
        return int.from_bytes(bytes.fromhex(h)[16:20], "little")
    except Exception:
        return None


def peek(addr_, n=4):
    r = raw(cmd="peek", addr=hex(addr_), len=str(n))
    try:
        j = json.loads(r)
        hx = j.get("hex") or ""
    except Exception:
        m = re.search(r'"hex":"([0-9a-fA-F]*)"', r)
        hx = m.group(1) if m else ""
    if not hx:
        raise RuntimeError("peek fail %s" % r[:120])
    return int.from_bytes(bytes.fromhex(hx)[:n], "little")


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    line = invoke_wait("get_Instance", ns=NS, name="AzurWorld")
    inst = addr(line)
    print("get_Instance | %s | obj=%s" % (line[:120], hex(inst) if inst else "0"))
    if not inst:
        print("FAIL|no_instance")
        return 1
    for meth in ("get_OnlineMode", "get_IsMulitPlayerOnlineMode", "get_CurWorldId"):
        t = invoke_wait(meth, ns=NS, name="AzurWorld", obj=hex(inst))
        v = hdr_i32(t)
        pv = None
        q = addr(t)
        if q:
            try:
                pv = peek(q + 0x10, 4)
            except Exception as e:
                pv = "peek_err:%s" % str(e)[:40]
        print("%s | %s | hdr_val=%s peek(+0x10)=%s" % (meth, t[:120], v, pv))
    return 0


if __name__ == "__main__":
    sys.exit(main())
