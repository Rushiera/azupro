# -*- coding: utf-8 -*-
"""tmp_invoke_probe：agent invoke + invout + peek 读 string 返回值（观测面工具）。
用法：py-run WorkSpace:tools/CatTemp/tmp_invoke_probe.py <ns> <name> <method> <args|空> [组间分隔用 ;]
      多组：args 用 ;; 分隔，method 用 ;; 分隔（一一对应）
示例：py-run ... Lens.Gameplay.Utility BuiltInLangStringUtility Get "str:alert_title|str:jp;;str:alert_title|str:en"
输出：每组一行 OK/ERR + argc + ret + 字符串值
判据：ret_type=System.String 且 exc=0x0 → 值即运行时真值。
"""
import json
import sys
import time
import urllib.request

AGENT = "http://127.0.0.1:18781/cmd"


def cmd(obj, timeout=10):
    req = urllib.request.Request(
        AGENT,
        data=json.dumps(obj).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="replace")


def read_il2cpp_string(addr_hex, maxlen=200):
    a = int(addr_hex, 16) + 0x10
    ln_len = 16 + min(maxlen, 110) * 2
    if ln_len > 256:
        ln_len = 256
    j = json.loads(cmd({"cmd": "peek", "addr": hex(a), "len": ln_len}))
    if not j.get("ok"):
        return None, None
    b = bytes.fromhex(j["hex"])
    ln = int.from_bytes(b[0:4], "little")
    data = b[4:4 + ln * 2]
    return data.decode("utf-16-le", errors="replace"), ln


def invoke(ns, name, method, args):
    cmd({"cmd": "invoke", "ns": ns, "name": name, "method": method, "args": args})
    out = ""
    for _ in range(60):
        time.sleep(0.05)
        out = cmd({"cmd": "invout"})
        if out and out not in ("running", "idle", "started"):
            break
    return out


def parse_ret(out):
    # OK method=Get argc=2 ret_type=System.String ret=0x13ed9e100 exc=0x0 ...
    kv = {}
    for tok in out.split():
        if "=" in tok:
            k, v = tok.split("=", 1)
            kv.setdefault(k, v)
    return kv


if __name__ == "__main__":
    ns = sys.argv[1] if len(sys.argv) > 1 else "Lens.Gameplay.Utility"
    name = sys.argv[2] if len(sys.argv) > 2 else "BuiltInLangStringUtility"
    method = sys.argv[3] if len(sys.argv) > 3 else "Get"
    argsets = sys.argv[4].split(";;") if len(sys.argv) > 4 and sys.argv[4] else [""]
    methods = method.split(";;")
    for i, a in enumerate(argsets):
        m = methods[i] if i < len(methods) else methods[0]
        out = invoke(ns, name, m, a)
        kv = parse_ret(out)
        ret = kv.get("ret", "")
        val = ""
        ln = ""
        if ret and ret.startswith("0x") and int(ret, 16) != 0 and kv.get("ret_type") == "System.String":
            val, ln = read_il2cpp_string(ret)
        print("IN %-40s -> %s" % (("%s(%s)" % (m, a)), out))
        if val is not None:
            print("   VALUE len=%s %r" % (ln, val))
