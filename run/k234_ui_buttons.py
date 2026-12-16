# -*- coding: utf-8 -*-
"""k234_ui_buttons —— 进程内 UI 按钮台账（不依赖截图；只读）。

为什么单独一个：截图路线在本作不可用（PrintWindow 全黑 / 置前被抢），而按钮本身是可读的——
本作不用 uGUI `UnityEngine.UI.Button`，按钮类是 **`Lens.Framework.UI.LButton`**（继承 LSelectable，
实现 IPointerClickHandler），agent 的 `find` 能一次枚举全量活跃实例。

用法：
  py-run workspace:azupro/raw/azupro/run/k234_ui_buttons.py                       # 默认 LButton，摘要 + 落盘
  py-run workspace:azupro/raw/azupro/run/k234_ui_buttons.py --rect                # 追加 RectTransform 几何
  py-run workspace:azupro/raw/azupro/run/k234_ui_buttons.py --cls Lens.Framework.UI/LSelectable
  py-run workspace:azupro/raw/azupro/run/k234_ui_buttons.py --out ../run/ui_buttons_<tag>.jsonl

判据：
  ① `find` 回 count=N 且 array 非 0（N=0 也是结论：当前没有该类型活跃实例）
  ② 每行 name/text 至少一个非空 —— 两者全空的行记 `nameless:true`，不当证据用
  ③ 退出码 0 = 全部字段读请求都拿到回执（单字段失败只记该字段 null，不中断）

边界：只读（FindObjectsOfType + getter/getfield/peek），不写游戏内存、不发输入、不抢前台。
"""
import json
import os
import struct
import sys
import time
import urllib.request

AGENT = "http://127.0.0.1:18781/cmd"
HERE = os.path.dirname(os.path.abspath(__file__))


def cmd(obj, timeout=15):
    req = urllib.request.Request(
        AGENT, data=json.dumps(obj).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read().decode("utf-8", "replace")
    try:
        return json.loads(body)
    except Exception:
        # `invout` 回执是纯文本（不是 JSON）——这里必须原样返回字符串，
        # 否则 invoke 的轮询永远拿不到结果（2026-12-10 实测：18 个按钮全 None 即此因）。
        return body


def peek(addr, ln):
    j = cmd({"cmd": "peek", "addr": hex(addr), "len": ln})
    if not isinstance(j, dict) or not j.get("ok"):
        return b""
    return bytes.fromhex(j["hex"])


def read_il2cpp_str(addr, maxlen=160):
    """Il2CppString: +0x10 int32 length / +0x14 UTF-16LE."""
    if not addr:
        return None
    b = peek(addr, 16 + min(maxlen, 110) * 2)
    if len(b) < 20:
        return None
    n = int.from_bytes(b[0x10:0x14], "little")
    if n <= 0 or n > maxlen:
        return None
    return b[0x14:0x14 + n * 2].decode("utf-16-le", errors="replace")


def invoke(ns, name, method, args="", obj=0):
    """单次 invoke + 轮询 invout；返回 (kv, raw)。同名连调有串位风险，调用方按 method_matched 判。"""
    body = {"cmd": "invoke", "ns": ns, "name": name, "method": method, "args": args}
    if obj:
        body["obj"] = hex(obj)
    cmd(body)
    out = ""
    for _ in range(60):
        time.sleep(0.02)
        out = cmd({"cmd": "invout"})
        if isinstance(out, dict):
            out = out.get("raw", "")
        if isinstance(out, str) and out not in ("running", "idle", "started", ""):
            break
    kv = {}
    for tok in (out if isinstance(out, str) else "").split():
        if "=" in tok:
            k, v = tok.split("=", 1)
            kv.setdefault(k, v)
    return kv, out


def ret_ptr(kv):
    r = kv.get("ret", "")
    if isinstance(r, str) and r.startswith("0x"):
        try:
            return int(r, 16)
        except ValueError:
            return 0
    return 0


def ret_bool(kv):
    r = kv.get("ret", "")
    if isinstance(r, str) and r.startswith("0x"):
        try:
            return int(r, 16) != 0
        except ValueError:
            return None
    if isinstance(r, str) and r in ("0", "1"):
        return r == "1"
    return None


def ret_int(kv):
    r = kv.get("ret", "")
    try:
        return int(r, 16) if isinstance(r, str) and r.startswith("0x") else int(r)
    except Exception:
        return None


def getfield(ns, name, field, obj):
    j = cmd({"cmd": "getfield", "ns": ns, "name": name, "field": field, "obj": hex(obj)})
    if not isinstance(j, dict) or not j.get("ok"):
        return 0, j
    v = j.get("value", "0x0")
    try:
        return (int(v, 16) if isinstance(v, str) and v.startswith("0x") else 0), j
    except ValueError:
        return 0, j


def array_ptrs(arr, cap):
    h = peek(arr, 0x20)
    if len(h) < 0x20:
        return 0, []
    n = struct.unpack("<Q", h[0x18:0x20])[0]
    take = min(n, cap)
    if take <= 0:
        return n, []
    elems = peek(arr + 0x20, take * 8)
    ptrs = [struct.unpack("<Q", elems[i * 8:(i + 1) * 8])[0] for i in range(len(elems) // 8)]
    return n, ptrs


def node_name(component):
    kb, _ = invoke("UnityEngine", "Component", "get_gameObject", "", component)
    go = ret_ptr(kb)
    if not go:
        return None, 0
    kn, _ = invoke("UnityEngine", "Object", "get_name", "", go)
    p = ret_ptr(kn)
    return (read_il2cpp_str(p) if p else None), go


def page_owner(go, depth=12):
    """父链上找第一个像页面/模块的节点名（page* / Module* / *Root），给出『这按钮属于谁』。"""
    kb, _ = invoke("UnityEngine", "GameObject", "get_transform", "", go)
    tr = ret_ptr(kb)
    chain = []
    for _ in range(depth):
        if not tr:
            break
        kn, _ = invoke("UnityEngine", "Object", "get_name", "", tr)
        p = ret_ptr(kn)
        nm = read_il2cpp_str(p) if p else None
        if nm:
            chain.append(nm)
        low = (nm or "").lower()
        if low.startswith("page") or low.startswith("module") or "root" in low:
            break
        kp, _ = invoke("UnityEngine", "Transform", "get_parent", "", tr)
        tr = ret_ptr(kp)
    owner = None
    for nm in chain:
        low = nm.lower()
        if low.startswith("page") or low.startswith("module") or "root" in low:
            owner = nm
            break
    return owner, chain


def rect_info(component):
    """RectTransform 几何：位置(world) / sizeDelta / anchoredPosition。坐标点击不靠截图，靠这几个数。"""
    kb, _ = invoke("UnityEngine", "Component", "get_transform", "", component)
    tr = ret_ptr(kb)
    if not tr:
        return None
    out = {}
    for m, key, wide in (("get_position", "pos", 24),
                         ("get_sizeDelta", "size", 16),
                         ("get_anchoredPosition", "anchored", 16)):
        kv, _ = invoke("UnityEngine", "RectTransform", m, "", tr)
        p = ret_ptr(kv)
        if not p:
            continue
        b = peek(p + 0x10, wide)
        vals = [struct.unpack("<f", b[i * 4:(i + 1) * 4])[0] for i in range(len(b) // 4)]
        out[key] = [round(v, 2) for v in vals]
    return out or None


def main():
    argv = sys.argv[1:]
    cls = "Lens.Framework.UI/LButton"
    cap = 400
    want_rect = False
    out_path = ""
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--cls" and i + 1 < len(argv):
            cls = argv[i + 1]
            i += 2
        elif a == "--cap" and i + 1 < len(argv):
            cap = int(argv[i + 1])
            i += 2
        elif a == "--rect":
            want_rect = True
            i += 1
        elif a == "--out" and i + 1 < len(argv):
            out_path = argv[i + 1]
            i += 2
        else:
            i += 1
    ns, _, name = cls.partition("/")
    st = cmd({"cmd": "state"})
    if not isinstance(st, dict) or not st.get("ok"):
        print("BLOCKED|agent_not_ready|%s" % st)
        return 2
    j = cmd({"cmd": "find", "ns": ns, "name": name})
    if not isinstance(j, dict) or not j.get("ok"):
        print("BLOCKED|find_failed|%s" % j)
        return 2
    count = int(j.get("count") or 0)
    arr = int(j.get("array", "0x0"), 16) if j.get("array") else 0
    print("CLS=%s/%s method=%s count=%d array=%s" % (ns, name, j.get("method"), count, hex(arr)))
    n, ptrs = array_ptrs(arr, cap) if arr else (0, [])
    if n and not ptrs:
        print("BLOCKED|array_unreadable|%x" % arr)
        return 2
    rows = []
    for idx, p in enumerate(ptrs):
        if not p:
            continue
        rec = {"i": idx, "ptr": hex(p)}
        nm, go = node_name(p)
        rec["name"] = nm
        if go:
            kb, _ = invoke("UnityEngine", "GameObject", "get_activeInHierarchy", "", go)
            rec["active"] = ret_bool(kb)
            owner, chain = page_owner(go)
            rec["owner"] = owner
            rec["chain"] = chain
        lt, _ = getfield("Lens.Framework.UI", "LButton", "m_Text", p)
        if lt:
            kv, _ = invoke("Lens.Framework.UI", "LText", "get_text", "", lt)
            tp = ret_ptr(kv)
            rec["text"] = read_il2cpp_str(tp) if tp else None
        kb2, _ = invoke("Lens.Framework.UI", "LButton", "IsInteractable", "", p)
        rec["interactable"] = ret_bool(kb2)
        # 闭包计数：onClick 上挂了几个持久监听器（C# 侧）；0 = C# 没接线（不等于没反应，Lua 侧可能接管）
        ke, _ = invoke("Lens.Framework.UI", "LButton", "get_onClick", "", p)
        ev = ret_ptr(ke)
        if ev:
            kc, _ = invoke("UnityEngine.Events", "UnityEventBase", "GetPersistentEventCount", "", ev)
            rec["persistent"] = ret_int(kc)
        if want_rect:
            rec["rect"] = rect_info(p)
        if not rec.get("name") and not rec.get("text"):
            rec["nameless"] = True
        rows.append(rec)
        tag = rec.get("text") or rec.get("name") or "?"
        print("  [%02d] %s | %-28s | %-10s | act=%s | i13=%s | p=%s" % (
            idx, hex(p), (tag if isinstance(tag, str) else "?")[:28],
            rec.get("owner") or "-", rec.get("active"), rec.get("interactable"),
            rec.get("persistent")))
    print("ROWS=%d / count=%d" % (len(rows), count))
    if not out_path:
        out_path = os.path.join(HERE, "ui_buttons_%s.jsonl" % time.strftime("%Y%m%d-%H%M%S"))
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(json.dumps({"cls": cls, "count": count, "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
                            "rows": rows}, ensure_ascii=False) + "\n")
    print("OUT=%s" % out_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
