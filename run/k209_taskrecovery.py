# -*- coding: utf-8 -*-
"""k209_taskrecovery.py — 读 `TaskRecoveryHandler` 状态机（#144-② 判据面，只读）。

为什么需要：2026-12-06 ts4 轮「带 node_values 的 9853」被客户端**静默接受**（MJLog 零
`9853 apply failed` / 零 `进度相关的数据`），但 `IsForbid` 仍 true 且 `GetForbidInput(27)=true`，
`TaskManager.m_executeIdList=0`。要判「恢复链卡在哪个状态」，必须直接读 handler。

路径（dump.cs L1181050 / L1183095 / L1183433）：
  AzurWorld.<TaskMgr> → TaskManager
    → m_taskCore (0x48) → TaskCore.m_baseHandleList (0x10, List<TaskBaseHandle>)
      → 逐元素 peek +0x0 = klass 指针；与 scan("TaskRecoveryHandler") 命中比对
        → +0x54 m_fullReconnectState（enum int）· +0x58 m_isRestoringTaskExecution（bool）
          +0x44 m_isCreated · +0x45 m_fullReconnectCompleteEventHandled · +0x50 m_isReconnectTypePending
另附：同名属性 getter `get_IsFullReconnectPending` / `get_HasFullReconnectFailed` /
      `get_IsTaskRecoveryReady` / `get_CanResumeFullReconnect`（invoke，串位防护同 k190）

用法：py-run workspace:azupro/raw/azupro/run/k209_taskrecovery.py [--tag tr1]
产物：run/k209_<tag>.json
"""
import json
import os
import re
import struct
import sys
import time
import urllib.request

AGENT = "http://127.0.0.1:18781/cmd"
NS_AZW = "Lens.Gameplay.Modules.Azur"
CLS_AZW = "AzurWorld"
NS_TASK = "Azur.Gameplay.Task"
CLS_TASK = "TaskManager"
CLS_HANDLER = "TaskRecoveryHandler"
RUN = os.path.dirname(os.path.abspath(__file__))

TAG = "tr1"
for i, a in enumerate(sys.argv):
    if a == "--tag" and i + 1 < len(sys.argv):
        TAG = sys.argv[i + 1]
OUT = os.path.join(RUN, "k209_%s.json" % TAG)


def post(obj, timeout=20.0):
    req = urllib.request.Request(AGENT, data=json.dumps(obj).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read().decode("utf-8", "replace")
    try:
        return json.loads(body)
    except Exception:
        return {"raw": body}


def unwrap(resp):
    if isinstance(resp, dict) and isinstance(resp.get("raw"), str):
        try:
            return json.loads(resp["raw"])
        except Exception:
            return resp
    return resp


def peek(addr, n):
    addr = int(addr or 0)
    if addr <= 0 or n <= 0:
        return b""
    # 🔴 `len` 必须是**字符串**（与 k190 同形）；传数字会让 agent 按错误长度读 → 进程崩溃
    #    （2026-12-06 03:59 实测：该写法把游戏进程直接带走）
    try:
        r = post({"cmd": "peek", "addr": hex(addr), "len": str(int(n))}, timeout=8.0)
    except Exception:
        return b""
    r = unwrap(r)
    hx = r.get("hex") or ""
    try:
        return bytes.fromhex(hx)
    except Exception:
        return b""


def peek_all(addr, n, chunk=256):
    out = b""
    while len(out) < n:
        take = min(chunk, n - len(out))
        b = peek(addr + len(out), take)
        if not b:
            break
        out += b
        if len(b) < take:
            break
    return out


def as_ptr(v):
    if v is None:
        return 0
    if isinstance(v, int):
        return v
    s = str(v)
    if re.match(r"^0x[0-9a-fA-F]+$", s):
        return int(s, 16)
    try:
        return int(s, 0) if re.fullmatch(r"-?\d+", s) else 0
    except Exception:
        return 0


def u64(b, off=0):
    return struct.unpack("<Q", b[off:off + 8])[0] if len(b) >= off + 8 else 0


def i32(b, off=0):
    return struct.unpack("<i", b[off:off + 4])[0] if len(b) >= off + 4 else None


def getfield(ns, name, field, obj=0):
    body = {"cmd": "getfield", "ns": ns, "name": name, "field": field}
    if obj:
        body["obj"] = hex(obj)
    return unwrap(post(body, timeout=20.0))


def scan(keyword):
    return post({"cmd": "scan", "keyword": keyword}, timeout=40.0)


def invocation(ns, name, method, obj=0, args="", wait_s=20.0, settle=1.5):
    try:
        prev = post({"cmd": "invout"}, timeout=8.0)
    except Exception:
        prev = None
    prev_s = json.dumps(prev, sort_keys=True)
    body = {"cmd": "invoke", "ns": ns, "name": name, "method": method, "args": args}
    if obj:
        body["obj"] = hex(obj)
    post(body, timeout=20.0)
    t0 = time.time()
    last = None
    while time.time() - t0 < wait_s:
        try:
            r = post({"cmd": "invout"}, timeout=8.0)
        except Exception:
            time.sleep(0.2)
            continue
        last = r
        raw = str(r.get("raw") or "")
        if ("method=" + method) in raw:
            if json.dumps(r, sort_keys=True) != prev_s or time.time() - t0 > settle:
                return r
        time.sleep(0.2)
    return last or {"raw": "timeout"}


def hdr_i32(r):
    h = str(r.get("hdr") or "")
    try:
        b = bytes.fromhex(h)
    except Exception:
        return None
    return i32(b, 8) if len(b) >= 12 else None


def hdr_bool(r):
    h = str(r.get("hdr") or "")
    try:
        b = bytes.fromhex(h)
    except Exception:
        return None
    return (b[8] != 0) if len(b) >= 9 else None


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    rec = {"tag": TAG, "t0": time.strftime("%Y-%m-%d %H:%M:%S"), "steps": [], "readings": {}}

    def log(msg, **kw):
        o = {"t": round(time.time(), 2), "msg": msg}
        o.update(kw)
        rec["steps"].append(o)
        print("[%s] %s %s" % (o["t"], msg, json.dumps(kw, ensure_ascii=False)[:500]), flush=True)

    # 1 TaskManager
    tm = as_ptr(getfield(NS_AZW, CLS_AZW, "<TaskMgr>k__BackingField").get("value"))
    log("taskmgr", ptr=hex(tm) if tm else None)
    if not tm:
        rec["verdict"] = {"blocked": "AzurWorld.<TaskMgr> 空（未进游戏 / 未初始化）"}
        open(OUT, "w", encoding="utf-8").write(json.dumps(rec, ensure_ascii=False, indent=1))
        return 2

    # 2 TaskCore → m_baseHandleList
    core = as_ptr(getfield(NS_TASK, CLS_TASK, "m_taskCore", obj=tm).get("value"))
    log("taskcore", ptr=hex(core) if core else None)
    if not core:
        rec["verdict"] = {"blocked": "TaskManager.m_taskCore = null"}
        open(OUT, "w", encoding="utf-8").write(json.dumps(rec, ensure_ascii=False, indent=1))
        return 2
    lst = as_ptr(getfield(NS_TASK, "TaskCore", "m_baseHandleList", obj=core).get("value"))
    h = peek_all(lst, 0x20) if lst else b""
    items = u64(h, 0x10)
    size = i32(h, 0x18) if len(h) >= 0x1C else None
    log("handle_list", ptr=hex(lst) if lst else None, items=hex(items) if items else None, size=size)
    rec["readings"]["handle_list"] = {"ptr": hex(lst) if lst else None,
                                      "size": size}

    # 3 scan 拿 TaskRecoveryHandler 的 klass 指针
    sc = scan(CLS_HANDLER)
    rec["readings"]["scan_raw"] = str(sc)[:4000]
    klass_names = {}
    txt = json.dumps(sc, ensure_ascii=False)
    for mm in re.finditer(r'"(?:klass|ptr|addr)"\s*:\s*"(0x[0-9a-fA-F]+)"[^}]*?"(?:name|cls)"\s*:\s*"([^"]*)"', txt):
        klass_names[int(mm.group(1), 16)] = mm.group(2)
    hit_klass = None
    for mm in re.finditer(r'"name"\s*:\s*"%s[^"]*"[^}]*?"(?:klass|ptr|addr)"\s*:\s*"(0x[0-9a-fA-F]+)"' % CLS_HANDLER, txt):
        hit_klass = int(mm.group(1), 16)
    # 兜底：按名字找最近的 0x 指针
    if hit_klass is None:
        idx = txt.find(CLS_HANDLER)
        if idx >= 0:
            cands = re.findall(r"0x[0-9a-fA-F]{6,}", txt[max(0, idx - 200):idx + 200])
            if cands:
                hit_klass = int(cands[0], 16)
    log("scan_handler", klass=hex(hit_klass) if hit_klass else None, names=len(klass_names))

    # 4 逐元素 klass + 候选字段
    handles = []
    n = min(int(size or 0), 32)
    if items and n > 0:
        raw = peek_all(items, n * 8)
        for k in range(min(n, len(raw) // 8)):
            p = u64(raw, k * 8)
            if not p:
                continue
            # 指针合理性（避开野指针：低地址 / 未对齐 / 超范围直接跳过，不做盲读）
            if p < 0x10000 or p > 0x7FFFFFFFFFFF or (p % 8):
                handles.append({"ptr": hex(p), "skipped": "implausible_ptr"})
                continue
            head = peek_all(p, 0x60)
            kl = u64(head, 0x0)
            handles.append({"ptr": hex(p), "klass": hex(kl),
                            "state_0x54": i32(head, 0x54),
                            "isRestoring_0x58": (head[0x58] != 0) if len(head) > 0x58 else None,
                            "isCreated_0x44": (head[0x44] != 0) if len(head) > 0x44 else None,
                            "handled_0x45": (head[0x45] != 0) if len(head) > 0x45 else None,
                            "pending_0x50": (head[0x50] != 0) if len(head) > 0x50 else None,
                            "is_handler": (hit_klass is not None and kl == hit_klass)})
    rec["readings"]["handles"] = handles
    log("handles", n=len(handles), is_handler=[x["ptr"] for x in handles if x.get("is_handler")])

    # 5 属性 getter（只对命中的 handler）
    tgt = next((x for x in handles if x.get("is_handler")), None)
    if tgt is None:
        rec["verdict"] = {"note": "未定位到 TaskRecoveryHandler 实例——klass 比对失败，看 scan_raw / handles"}
        log("verdict", note="handler 未定位")
    else:
        hp = int(tgt["ptr"], 16)
        props = {}
        for meth in ("get_IsReconnectTypePending", "get_IsFullReconnectPending",
                     "get_HasFullReconnectFailed", "get_IsTaskRecoveryReady",
                     "get_CanResumeFullReconnect"):
            r = invocation(NS_TASK, CLS_HANDLER, meth, obj=hp, wait_s=12.0)
            props[meth] = {"raw": str(r.get("raw") or r)[:220], "value": hdr_bool(r)}
            log("prop", method=meth, value=props[meth]["value"])
        rec["readings"]["props"] = props
        rec["verdict"] = {"handler": tgt["ptr"], "state_0x54": tgt["state_0x54"],
                          "isRestoringTaskExecution": tgt["isRestoring_0x58"],
                          "props": {k: v["value"] for k, v in props.items()}}
        log("verdict", **rec["verdict"])

    open(OUT, "w", encoding="utf-8").write(json.dumps(rec, ensure_ascii=False, indent=1))
    print("out=%s" % OUT, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
