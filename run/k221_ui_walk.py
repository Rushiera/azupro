# -*- coding: utf-8 -*-
"""UI 树走查（只读）：从一个组件实例出发，向上走父链、再向下枚举子节点名字/激活态。

用法：
  py-run workspace:azupro/raw/azupro/run/k221_ui_walk.py <组件地址hex> [--up 8] [--down 2]
判据：输出 = 从根到叶的 GameObject 名 + activeSelf/activeInHierarchy；用于「这行字/这张图挂在哪」。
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


def invoke(ns, name, method, args="", obj=None):
    body = {"cmd": "invoke", "ns": ns, "name": name, "method": method, "args": args}
    if obj:
        body["obj"] = hex(obj)
    cmd(body)
    for _ in range(120):
        time.sleep(0.03)
        out = cmd({"cmd": "invout"})
        if not isinstance(out, str) or out in ("running", "idle", "started"):
            continue
        # 槽是共享的：别的方法（如卡住的 DoString）可能后写覆盖 → 只认 method 匹配的回执
        if kv(out).get("method") == method or out.startswith("ERR"):
            return out
    return "timeout"


def kv(out):
    d = {}
    for tok in (out or "").split():
        if "=" in tok:
            k, v = tok.split("=", 1)
            d.setdefault(k, v)
    return d


def num(v):
    try:
        return int(v, 16) if isinstance(v, str) and v.startswith("0x") else int(v)
    except Exception:
        return 0


def get_obj(comp):
    r = kv(invoke("UnityEngine", "Component", "get_gameObject", "", comp))
    return num(r.get("ret", "0"))


def get_name(go):
    r = kv(invoke("UnityEngine", "Object", "get_name", "", go))
    return r.get("ret", "")


def read_str(addr):
    if not addr:
        return ""
    j = cmd({"cmd": "peek", "addr": hex(addr), "len": 200})
    if not isinstance(j, dict) or not j.get("ok"):
        return ""
    b = bytes.fromhex(j["hex"])
    n = int.from_bytes(b[0:4], "little") if len(b) >= 4 else 0
    return b[4:4 + min(n, 90) * 2].decode("utf-16-le", errors="replace")


def component_transform(comp):
    r = kv(invoke("UnityEngine", "Component", "get_transform", "", comp))
    return num(r.get("ret", "0"))


def tr_parent(tr):
    r = kv(invoke("UnityEngine", "Transform", "get_parent", "", tr))
    return num(r.get("ret", "0"))


def tr_child_count(tr):
    r = kv(invoke("UnityEngine", "Transform", "get_childCount", "", tr))
    return num(r.get("ret", "0"))


def tr_child(tr, i):
    r = kv(invoke("UnityEngine", "Transform", "GetChild", str(i), tr))
    return num(r.get("ret", "0"))


def tr_go(tr):
    r = kv(invoke("UnityEngine", "Component", "get_gameObject", "", tr))
    return num(r.get("ret", "0"))


def go_active(go):
    r = kv(invoke("UnityEngine", "GameObject", "get_activeSelf", "", go))
    return r.get("ret", "")
def go_active_h(go):
    r = kv(invoke("UnityEngine", "GameObject", "get_activeInHierarchy", "", go))
    return r.get("ret", "")


def main():
    argv = sys.argv[1:]
    comp = int(argv[0], 16)
    up = 8
    down = 2
    if "--up" in argv:
        up = int(argv[argv.index("--up") + 1])
    if "--down" in argv:
        down = int(argv[argv.index("--down") + 1])
    tr = component_transform(comp)
    chain = []
    cur = tr
    for _ in range(up):
        if not cur:
            break
        go = tr_go(cur)
        chain.append((cur, go, get_name(go)))
        cur = tr_parent(cur)
    print("== up-chain (%d) ==" % len(chain))
    for t, g, n in chain:
        print("  tr=%x go=%x name=%r active=%s/%s children=%d"
              % (t, g, n, go_active(g), go_active_h(g), tr_child_count(t)))

    def walk(t, depth, indent):
        n = tr_child_count(t)
        for i in range(n):
            c = tr_child(t, i)
            if not c:
                continue
            g = tr_go(c)
            print("%s- %r active=%s/%s ch=%d tr=%x"
                  % (indent, get_name(g), go_active(g), go_active_h(g), tr_child_count(c), c))
            if depth > 1:
                walk(c, depth - 1, indent + "   ")

    root = chain[-1][0] if chain else tr
    print("== down-tree from %r (depth=%d) ==" % (chain[-1][2] if chain else "?", down))
    walk(root, down, "  ")


if __name__ == "__main__":
    main()
