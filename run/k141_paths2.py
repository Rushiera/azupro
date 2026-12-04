# -*- coding: utf-8 -*-
"""k141_paths2：读 `MemoryMapHelper.m_Streams` 4 个 stream 的 `path`（todo §九 #99 · 第 3 版，已通）。

与 k139 的差别（2026-12-04 20:2x 实锤）：
  · `getfield` 的**正确字段名**是 `<path>k__BackingField`（`field":"path"` → `field_not_found`）
  · `getfield` 对 string 字段**直接返回文本**（不是指针）——回执形如
      {"ok":true,"field":"<path>k__BackingField","type":"System.String",
       "value":""Assets/ResourcesAssets/Config/VString/vstring.bytes""}
    所以**不需要 peek**（k138 那次崩在盲 peek；本脚本全程不 peek 未知地址）
  · `invoke` 是异步的（有回 `raw:"started"`）→ 本脚本不用 invoke
  · 实现类已定死：klass 0x40fe3450 = `Azur.Core.MMap.LittleEndianStream`（`scan keyword=Endian` 命中）

三态判据：
  A 任一路径含 `table_data.bytes` / `NewTableMMap` → `found`
  B 读到 1..4 条路径但都不含目标串 → `paths_only`
  C 读不到 → `blocked`

用法：py-run k141_paths2.py [--wait 秒] [--tag 名]
产物：run/k141_<tag>.json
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
IMPL = "LittleEndianStream"
F_PATH = "<path>k__BackingField"
F_START = "<contentStartPosition>k__BackingField"
TARGET = ("table_data", "NewTableMMap", "NewTable")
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

REC = {"tag": TAG, "t0": time.strftime("%Y-%m-%dT%H:%M:%S"), "steps": [], "streams": []}
OUT = open(os.path.join(RUN, "k141_%s.json" % TAG), "w", encoding="utf-8")


def log(msg, **kw):
    o = {"t": round(time.time() - T0, 2), "msg": msg}
    o.update(kw)
    REC["steps"].append(o)
    print("[%5.2fs] %s %s" % (time.time() - T0, msg, json.dumps(kw, ensure_ascii=False)[:400]), flush=True)


def finish(verdict):
    REC["verdict"] = verdict
    json.dump(REC, OUT, ensure_ascii=False, indent=1)
    OUT.close()
    print("verdict=%s streams=%d out=k141_%s.json" % (verdict, len(REC["streams"]), TAG))
    sys.exit(0 if verdict in ("found", "paths_only") else 2)


def post(obj, timeout=25.0):
    data = json.dumps(obj).encode("utf-8")
    req = urllib.request.Request(AGENT + "/cmd", data=data,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read().decode("utf-8", "replace")
    try:
        return json.loads(body)
    except Exception:
        try:
            return json.loads(json.loads(body))
        except Exception:
            return {"ok": False, "raw": body[:400]}


def alive():
    try:
        with urllib.request.urlopen(AGENT + "/", timeout=2.0) as r:
            return True, r.read().decode("utf-8", "replace")[:160]
    except Exception as e:
        return False, repr(e)[:120]


def peek(addr, n):
    try:
        r = post({"cmd": "peek", "addr": hex(int(addr)), "len": str(int(n))}, timeout=8.0)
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


def unwrap(resp):
    """getfield 回执外层可能是 {"ok":false,"raw":"{...}"} 或直给 → 统一取内层 dict。"""
    if not isinstance(resp, dict):
        return {}
    if resp.get("ok") is True:
        return resp
    raw = resp.get("raw")
    if isinstance(raw, str) and raw.startswith("{"):
        try:
            return json.loads(raw)
        except Exception:
            return resp
    return resp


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

# ---------- 1 statics → List ----------
st = post({"cmd": "statics", "ns": NS, "name": CLS}, timeout=30.0)
txt = st.get("raw") if isinstance(st.get("raw"), str) else json.dumps(st, ensure_ascii=False)
m = re.search(r'"m_Streams"\s*:\s*"(0x[0-9a-fA-F]+)"', txt)
if not m:
    log("m_Streams 未取到 → blocked", seg=txt[:300])
    finish("blocked")
streams = int(m.group(1), 16)
rm = re.search(r'"m_ReadFromMemory"\s*:\s*"(true|false|1|0)"', txt)
log("statics", m_Streams=hex(streams), m_ReadFromMemory=(rm.group(1) if rm else None))

lb = peek(streams, 0x28)
items, size = q(lb, 0x10), i32(lb, 0x18)
log("List", items=(hex(items) if items else None), size=size)
if not items or size is None or size < 0 or size > 64:
    finish("blocked")

ab = peek(items, 0x20 + size * 8)
if len(ab) < 0x20 + size * 8:
    log("items 读不全", got=len(ab))
    finish("blocked")

# ---------- 2 逐元素 getfield path ----------
for n in range(size):
    ob = q(ab, 0x20 + n * 8)
    if not ob:
        continue
    rec = {"n": n, "obj": hex(ob), "path": None, "content_start": None}
    try:
        r = unwrap(post({"cmd": "getfield", "ns": NS, "name": IMPL, "field": F_PATH, "obj": hex(ob)},
                        timeout=20.0))
    except Exception as e:
        r = {"err": repr(e)[:120]}
    rec["path"] = r.get("value")
    rec["path_type"] = r.get("type")
    if not rec["path"]:
        rec["path_err"] = r.get("error") or r.get("raw") or r.get("err")
    try:
        r2 = unwrap(post({"cmd": "getfield", "ns": NS, "name": IMPL, "field": F_START, "obj": hex(ob)},
                         timeout=15.0))
        rec["content_start"] = r2.get("value")
    except Exception:
        pass
    REC["streams"].append(rec)
    log("stream", **rec)

matched = [s for s in REC["streams"] if s.get("path") and any(t in s["path"] for t in TARGET)]
REC["matched"] = matched
if matched:
    log("命中目标", n=len(matched), paths=[x["path"] for x in matched])
    finish("found")
if any(s.get("path") for s in REC["streams"]):
    finish("paths_only")
finish("blocked")
