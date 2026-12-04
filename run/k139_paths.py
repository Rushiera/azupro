# -*- coding: utf-8 -*-
"""k139_paths：读 `MemoryMapHelper.m_Streams`（List<IMMapViewStream>）4 个元素的 `path`（todo §九 #99）。

🔴 与前两版的关系（本会话静态实锤，dump.cs 3248287–3248323）
    `m_Streams` **不是 Dictionary**，是 `List<IMMapViewStream>`（`// 0x10`）⇒ #99 原话「读 4 个 key」不成立，
    正确目标是 4 个 stream 的 `path` 属性。`List<T>` = `_items(+0x10) / _size(+0x18)`。

🔴 只读「托管给出的指针」（2026-12-04 20:09 崩一次后的纪律）
    k138 用「在任意指针附近扫字符串指针」的启发式，触发了整进程崩溃（WER BlueScreen/WHEA 事件同刻，
    崩溃归因未定）。本脚本改成：**只对「来自托管字段 / 托管返回值」的指针做 peek**——
      · m_Streams 指针 ← `statics`
      · items / size ← `m_Streams+0x10/+0x18`
      · 元素指针 ← `items+0x20+n*8`
      · path 字符串 ← `getfield`（字段名候选）或 `invoke get_path`（托管返回值）
    不再对未知地址做 bulk peek。

三态判据：
  A 任一路径含 `table_data.bytes` / `NewTable` → `found`（打印类名 + 偏移 + 全串）
  B 读到 1..4 条路径但都不含目标串 → `paths_only`
  C m_Streams 空 / 读不到 → `blocked`（写「未取到」，不写「没有」）

用法：py-run k139_paths.py [--wait 秒] [--tag 名]
产物：run/k139_<tag>.json
"""
import json
import os
import re
import sys
import time
import urllib.request

AGENT = "http://127.0.0.1:18781"
RUN = os.path.dirname(os.path.abspath(__file__))
NS = "Azur.Core.MMap"
CLS = "MemoryMapHelper"
IMPLS = ("LittleEndianStream", "NormalFileStream")
FIELD_NAMES = ("<path>k__BackingField", "path", "<path>")
OFFS = (0x38, 0x18)  # LittleEndianStream / NormalFileStream
TARGET_SUBSTR = ("table_data", "NewTable", "NewTableMMap")
T0 = time.time()

WAIT, TAG = 0.0, time.strftime("%H%M%S")
argv = sys.argv[1:]
i = 0
while i < len(argv):
    if argv[i] == "--wait" and i + 1 < len(argv):
        WAIT = float(argv[i + 1]); i += 2
    elif argv[i] == "--tag" and i + 1 < len(argv):
        TAG = argv[i + 1]; i += 2
    else:
        i += 1

REC = {"tag": TAG, "t0": time.strftime("%Y-%m-%dT%H:%M:%S"), "steps": [], "streams": [], "raw": {}}
OUT = open(os.path.join(RUN, "k139_%s.json" % TAG), "w", encoding="utf-8")


def log(msg, **kw):
    o = {"t": round(time.time() - T0, 2), "msg": msg}
    o.update(kw)
    REC["steps"].append(o)
    print("[%6.2fs] %s %s" % (time.time() - T0, msg, json.dumps(kw, ensure_ascii=False)[:400]), flush=True)


def finish(verdict):
    REC["verdict"] = verdict
    json.dump(REC, OUT, ensure_ascii=False, indent=1)
    OUT.close()
    print("verdict=%s streams=%d out=k139_%s.json" % (verdict, len(REC["streams"]), TAG))
    sys.exit(0 if verdict in ("found", "paths_only") else 2)


def post(obj, timeout=20.0):
    data = json.dumps(obj).encode("utf-8")
    req = urllib.request.Request(AGENT + "/cmd", data=data,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read().decode("utf-8", "replace")
    try:
        return json.loads(body)
    except Exception:
        return {"ok": False, "raw": body[:300]}


def alive():
    try:
        with urllib.request.urlopen(AGENT + "/", timeout=2.0) as r:
            return True, r.read().decode("utf-8", "replace")[:180]
    except Exception as e:
        return False, repr(e)[:120]


def peek(addr, n, timeout=10.0):
    try:
        r = post({"cmd": "peek", "addr": hex(int(addr)), "len": str(int(n))}, timeout=timeout)
    except Exception:
        return b""
    hx = r.get("hex") or ""
    try:
        return bytes.fromhex(hx) if hx else b""
    except Exception:
        return b""


def q(b, off):
    return int.from_bytes(b[off:off + 8], "little") if off + 8 <= len(b) else None


def i32(b, off):
    return int.from_bytes(b[off:off + 4], "little", signed=True) if off + 4 <= len(b) else None


def read_managed_str(addr, maxlen=400):
    """读托管 string（length 在 +0x10，字符从 +0x14）。addr 必须来自托管返回值/字段。"""
    if not addr:
        return None
    b = peek(addr, 0x20 + 2 * maxlen, timeout=8.0)
    if len(b) < 0x20:
        return None
    ln = i32(b, 0x10)
    if ln is None or ln < 0 or ln > maxlen:
        return None
    raw = b[0x14:0x14 + 2 * ln]
    if len(raw) != 2 * ln:
        return None
    try:
        return raw.decode("utf-16-le")
    except Exception:
        return None


# ---------- 0 等 agent ----------
end = time.time() + max(WAIT, 0.5)
while True:
    ok, info = alive()
    if ok:
        log("agent alive", root=info)
        break
    if time.time() > end:
        log("agent 不可用 → blocked", err=info)
        finish("blocked")
    time.sleep(1.5)

# ---------- 1 statics → m_Streams ----------
st = post({"cmd": "statics", "ns": NS, "name": CLS}, timeout=30.0)
REC["raw"]["statics"] = st
txt = st.get("raw") if isinstance(st.get("raw"), str) else json.dumps(st, ensure_ascii=False)
streams = None
m = re.search(r'"m_Streams"\s*:\s*"(0x[0-9a-fA-F]+)"', txt)
if m:
    streams = int(m.group(1), 16)
mem = re.search(r'"m_ReadFromMemory"\s*:\s*"(true|false|1|0)"', txt)
log("statics", m_Streams=(hex(streams) if streams else None),
    m_ReadFromMemory=(mem.group(1) if mem else None))
if not streams:
    log("m_Streams 指针未取到 → blocked", seg=txt[:300])
    finish("blocked")

# ---------- 2 List 结构 ----------
lb = peek(streams, 0x28)
items, size = q(lb, 0x10), i32(lb, 0x18)
log("List", items=(hex(items) if items else None), size=size)
if not items or size is None or size < 0 or size > 64:
    log("List 结构不符 → blocked")
    finish("blocked")

ab = peek(items, 0x20 + size * 8)
if len(ab) < 0x20 + size * 8:
    log("items 数组读不全", got=len(ab))
    finish("blocked")

# ---------- 3 每个元素读 path ----------
for n in range(size):
    ob = q(ab, 0x20 + n * 8)
    if not ob:
        continue
    hdr = peek(ob, 0x60, timeout=8.0)
    klass = q(hdr, 0)
    rec = {"n": n, "obj": hex(ob), "klass": (hex(klass) if klass else None),
           "impl": [], "path": None, "via": None}

    # 3a getfield（按类名 × 字段名候选）
    for impl in IMPLS:
        for fn in FIELD_NAMES:
            try:
                r = post({"cmd": "getfield", "ns": NS, "name": impl, "field": fn, "obj": hex(ob)},
                         timeout=15.0)
            except Exception:
                continue
            val = r.get("value")
            if not val or val in ("0x0", "null"):
                continue
            try:
                p = int(str(val), 0)
            except Exception:
                continue
            s = read_managed_str(p)
            if s:
                rec["impl"].append({"impl": impl, "field": fn, "ptr": hex(p), "path": s})
                rec["path"] = rec["path"] or s
                rec["via"] = rec["via"] or ("getfield:%s.%s" % (impl, fn))
                break
        if rec["path"]:
            break

    # 3b 兜底 invoke get_path
    if not rec["path"]:
        for impl in IMPLS:
            try:
                r = post({"cmd": "invoke", "ns": NS, "name": impl, "method": "get_path",
                          "obj": hex(ob)}, timeout=20.0)
            except Exception:
                continue
            if not r.get("ok", True):
                continue
            o = post({"cmd": "invout"}, timeout=15.0)
            ret = str(o.get("ret") or o.get("value") or "")
            if not ret.startswith("0x"):
                continue
            s = read_managed_str(int(ret, 0))
            if s:
                rec["path"] = s
                rec["via"] = "invoke:%s.get_path" % impl
                break

    # 3c 最后手段：按实现类偏移读字段指针（偏移来自 dump.cs，非扫描）
    if not rec["path"]:
        for off in OFFS:
            p = q(hdr, off)
            s = read_managed_str(p) if p else None
            if s:
                rec["path"] = s
                rec["via"] = "peek+0x%02x" % off
                break

    REC["streams"].append(rec)
    log("stream", **{k: rec[k] for k in ("n", "obj", "klass", "path", "via")})

matched = [s for s in REC["streams"] if s["path"] and any(t in s["path"] for t in TARGET_SUBSTR)]
REC["matched"] = matched
if matched:
    finish("found")
if any(s["path"] for s in REC["streams"]):
    finish("paths_only")
finish("blocked")
