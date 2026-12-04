# -*- coding: utf-8 -*-
"""k143_table_stream：一条命令回答「表数据是哪个文件」（todo §九 #99 的可复跑判据）。

判据（三段，每段都打印）：
  ① `MemoryMapHelper.m_Streams`（`List<IMMapViewStream>`，size 应为 4）→ 逐元素 `getfield <path>k__BackingField`
  ② `invoke TableMgr.get_mmapStream` → `invout` 取 `ret`（`IMMapViewStream` 指针）
  ③ 把 ② 的指针与 ① 的元素比对 → 打印「表数据流 = 第 n 个元素 = <path>」

注意（2026-12-04 实锤的两条坑）：
  · `getfield` 的字段名必须是 `<path>k__BackingField`（`path` → `field_not_found`）
  · `getfield` 对 string 直接返回文本（回执里 `value` 带一层 JSON 转义的双引号）——不需要 peek
  · `invoke` 是异步：回 `started`，结果用 `invout` 取；`ret` 是托管对象指针

用法：py-run k143_table_stream.py [--tag 名]
产物：run/k143_<tag>.json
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
F_PATH = "<path>k__BackingField"
F_START = "<contentStartPosition>k__BackingField"
TAG = sys.argv[2] if len(sys.argv) > 2 and sys.argv[1] == "--tag" else time.strftime("%H%M%S")
T0 = time.time()
REC = {"tag": TAG, "steps": [], "streams": [], "table_stream": None}
OUT = open(os.path.join(RUN, "k143_%s.json" % TAG), "w", encoding="utf-8")


def log(msg, **kw):
    o = {"t": round(time.time() - T0, 2), "msg": msg}
    o.update(kw)
    REC["steps"].append(o)
    print("[%5.2fs] %s %s" % (time.time() - T0, msg, json.dumps(kw, ensure_ascii=False)[:300]), flush=True)


def post(obj, timeout=25.0):
    data = json.dumps(obj).encode("utf-8")
    req = urllib.request.Request(AGENT + "/cmd", data=data,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read().decode("utf-8", "replace")
    for parse in (lambda b: json.loads(b), lambda b: json.loads(json.loads(b))):
        try:
            return parse(body)
        except Exception:
            continue
    return {"ok": False, "raw": body[:300]}


def peek(addr, n):
    r = post({"cmd": "peek", "addr": hex(int(addr)), "len": str(int(n))}, timeout=8.0)
    try:
        return bytes.fromhex(r.get("hex") or "")
    except Exception:
        return b""


def q(b, off):
    return int.from_bytes(b[off:off + 8], "little") if off + 8 <= len(b) else None


def i32(b, off):
    return int.from_bytes(b[off:off + 4], "little", signed=True) if off + 4 <= len(b) else None


def inner(resp):
    """getfield 回执可能是 {"ok":true,...} 或 {"ok":false,"raw":"{...}"}。"""
    if isinstance(resp, dict) and resp.get("ok") is True:
        return resp
    raw = resp.get("raw") if isinstance(resp, dict) else None
    if isinstance(raw, str) and raw.startswith("{"):
        try:
            return json.loads(raw)
        except Exception:
            pass
    return resp if isinstance(resp, dict) else {}


# ① m_Streams
st = post({"cmd": "statics", "ns": NS, "name": "MemoryMapHelper"}, timeout=30.0)
txt = st.get("raw") if isinstance(st.get("raw"), str) else json.dumps(st, ensure_ascii=False)
m = re.search(r'"m_Streams"\s*:\s*"(0x[0-9a-fA-F]+)"', txt)
if not m:
    log("m_Streams 未取到 → blocked", seg=txt[:200])
    json.dump(REC, OUT, ensure_ascii=False, indent=1); OUT.close(); sys.exit(2)
streams = int(m.group(1), 16)
rm = re.search(r'"m_ReadFromMemory"\s*:\s*"(true|false|1|0)"', txt)
log("statics", m_Streams=hex(streams), m_ReadFromMemory=(rm.group(1) if rm else None))

lb = peek(streams, 0x28)
items, size = q(lb, 0x10), i32(lb, 0x18)
log("List", items=(hex(items) if items else None), size=size)
if not items or not size:
    json.dump(REC, OUT, ensure_ascii=False, indent=1); OUT.close(); sys.exit(2)

ab = peek(items, 0x20 + size * 8)
for n in range(size):
    ob = q(ab, 0x20 + n * 8)
    if not ob:
        continue
    d = inner(post({"cmd": "getfield", "ns": NS, "name": "LittleEndianStream",
                    "field": F_PATH, "obj": hex(ob)}, timeout=20.0))
    cs = inner(post({"cmd": "getfield", "ns": NS, "name": "LittleEndianStream",
                     "field": F_START, "obj": hex(ob)}, timeout=15.0))
    rec = {"n": n, "obj": hex(ob), "path": d.get("value"), "content_start": cs.get("value")}
    REC["streams"].append(rec)
    log("stream", **rec)

# ② get_mmapStream
post({"cmd": "invoke", "ns": "Azur.Gameplay.Core.Table", "name": "TableMgr",
      "method": "get_mmapStream"}, timeout=20.0)
ret = None
for _ in range(20):
    o = post({"cmd": "invout"}, timeout=15.0)
    if isinstance(o, dict) and str(o.get("ret", "")).startswith("0x"):
        ret = str(o.get("ret"))
        break
    time.sleep(0.3)
log("invoke get_mmapStream", ret=ret)

# ③ 比对
if ret:
    for rec in REC["streams"]:
        if rec["obj"].lower() == ret.lower():
            REC["table_stream"] = rec
            log("表数据流 = 第 %d 个元素" % rec["n"], path=rec["path"], content_start=rec["content_start"])

json.dump(REC, OUT, ensure_ascii=False, indent=1)
OUT.close()
print("table_stream_path=%s out=k143_%s.json" % (REC["table_stream"]["path"] if REC["table_stream"] else None, TAG))
