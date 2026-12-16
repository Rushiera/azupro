# -*- coding: utf-8 -*-
"""读 nested 类型的实例字段（名字 / 偏移 / 类型）。

为什么要这条路：IL2CPP 的 image 哈希表只登记顶层类型，`fields` 命令走的
`il2cpp_class_from_name` 对 nested（如 Protocal.Cs.PlayerData）一律 class_not_found。
能走的入口：System.Type 对象 +16 = Il2CppType*，Il2CppType +0 = klass（实测 type=0x12 CLASS）。

链路
  ① invoke System.RuntimeType.GetFields(BindingFlags=52 /*Instance|Public|NonPublic*/) → FieldInfo[]
  ② peek 数组：+24 = 长度，+32 起是元素指针
  ③ 每个 FieldInfo 对象 +24 = Il2CppField*；Il2CppField：+0 name(Il2CppString*) · +8 type · +24 offset(int32)
  ④ peek name 字符串：+16 长度，+24 起 UTF-16LE

用法
  py-run workspace:azupro/raw/azupro/run/pd_fields.py 0x171024b240
"""
import json
import sys
import time
import urllib.request

BASE = "http://127.0.0.1:18781/cmd"


def cmd(obj):
    req = urllib.request.Request(BASE, data=json.dumps(obj).encode(),
                                 headers={"Content-Type": "application/json"})
    return urllib.request.urlopen(req, timeout=15).read().decode("utf-8", "replace")


def cmd_json(obj):
    t = cmd(obj)
    try:
        return json.loads(t)
    except Exception:
        return {"raw": t}


def peek(addr, n=64):
    r = cmd_json({"cmd": "peek", "addr": hex(addr), "len": str(n)})
    if not r.get("ok"):
        raise RuntimeError("peek fail %s %s" % (hex(addr), r))
    return bytes.fromhex(r["hex"])


def invoke_wait(ns, name, method, obj=0, args=""):
    cmd_json({"cmd": "invoke", "ns": ns, "name": name, "method": method,
              "obj": hex(obj) if obj else "", "args": args})
    for _ in range(400):
        t = cmd({"cmd": "invout"})
        if t.startswith("OK ") or t.startswith("ERR"):
            return t
        time.sleep(0.02)
    return "TIMEOUT"


def u64(b, off):
    return int.from_bytes(b[off:off + 8], "little")


def i32(b, off):
    return int.from_bytes(b[off:off + 4], "little", signed=True)


def read_str(p):
    """Il2CppField.name 是 const char*（C 字符串），不是 Il2CppString 对象。"""
    if not p:
        return ""
    b = peek(p, 96)
    end = b.find(b"\x00")
    return b[:end if end >= 0 else len(b)].decode("utf-8", "replace")


def ret_addr(txt):
    for tok in txt.split():
        if tok.startswith("ret=") and tok[4:].startswith("0x"):
            return int(tok[4:], 16)
    return 0


def main():
    typ = int(sys.argv[1], 16) if len(sys.argv) > 1 else 0
    if not typ:
        print("usage: pd_fields.py 0x<TypeObjPtr>")
        return 2
    line = invoke_wait("System", "RuntimeType", "GetFields", typ, "52")
    print("invoke:", line)
    arr = ret_addr(line)
    if not arr:
        return 3
    head = peek(arr, 48)
    n = i32(head, 24)
    print(json.dumps({"type": hex(typ), "count": n}, ensure_ascii=False))
    for k in range(max(0, min(n, 64))):
        # 数组体从 +32 开始：第 k 个元素指针在 arr+32+8k
        p = u64(peek(arr, 40 + 8 * k), 32 + 8 * k)
        fi = peek(p, 40)
        fld = u64(fi, 24)
        fb = peek(fld, 32)
        nm = read_str(u64(fb, 0))
        tp = u64(fb, 8)
        off = i32(fb, 24)
        print(json.dumps({"i": k, "name": nm, "off": off, "type": hex(tp),
                          "fieldinfo": hex(p), "field": hex(fld)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
