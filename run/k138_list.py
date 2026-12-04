# -*- coding: utf-8 -*-
"""k138_list：读 `MemoryMapHelper.m_Streams` 的 4 个 stream 的 `path`（todo §九 #99 · 校正后路线）。

🔴 判据更正（本会话静态实锤，`dump.cs` 3248287–3248323）：
    `m_Streams` **不是 Dictionary**，是 `List<IMMapViewStream>`（字段注释 `// 0x10`）——
    所以 #99 原话「读 4 个 key」不成立，正确目标是 **4 个元素的 `path` 属性**（接口 `IMMapViewStream.path`，
    Slot 4）。`List<T>` 布局 = `_items(+0x10) / _size(+0x18) / _version(+0x1c)`。

path 字段偏移（按实现类，dump.cs 实读）：
    `LittleEndianStream`：`<path>k__BackingField` = **+0x38**（3247082）
    `NormalFileStream`  ：`<path>k__BackingField` = **+0x18**（3248451）
    ⇒ 两个偏移都试；读到合法 UTF-16 串即候选，两边同时有值则两个都打印。

三态判据：
  A 任一路径含 `table_data.bytes` / `NewTable` → `found`（同时打印 stream 类型与路径全串）
  B 4 条路径都读到但都不含目标串 → `paths_only`（列出 4 条，属有效结论）
  C m_Streams 空 / 读不到 → `blocked` / `empty`（写「未取到」，不写「没有」）

用法：
  py-run k138_list.py [--wait 秒] [--loop 次数] [--interval 秒] [--tag 名]
  --loop >1 时轮询采样（表懒加载），每次落一条 step。
产物：run/k138_<tag>.json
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
PATH_OFFS = (0x38, 0x18)  # LittleEndianStream / NormalFileStream
TARGET_SUBSTR = ("table_data", "NewTable", "NewTableMMap", "table")
T0 = time.time()

WAIT, LOOP, INTERVAL, TAG = 0.0, 1, 10.0, time.strftime("%H%M%S")
argv = sys.argv[1:]
i = 0
while i < len(argv):
    a = argv[i]
    if a == "--wait" and i + 1 < len(argv):
        WAIT = float(argv[i + 1]); i += 2
    elif a == "--loop" and i + 1 < len(argv):
        LOOP = int(argv[i + 1]); i += 2
    elif a == "--interval" and i + 1 < len(argv):
        INTERVAL = float(argv[i + 1]); i += 2
    elif a == "--tag" and i + 1 < len(argv):
        TAG = argv[i + 1]; i += 2
    else:
        i += 1

REC = {"tag": TAG, "t0": time.strftime("%Y-%m-%dT%H:%M:%S"), "steps": [], "paths": [], "raw": {}}
OUT = open(os.path.join(RUN, "k138_%s.json" % TAG), "w", encoding="utf-8")


def log(msg, **kw):
    o = {"t": round(time.time() - T0, 2), "msg": msg}
    o.update(kw)
    REC["steps"].append(o)
    print("[%6.2fs] %s %s" % (time.time() - T0, msg, json.dumps(kw, ensure_ascii=False)[:500]), flush=True)


def finish(verdict):
    REC["verdict"] = verdict
    json.dump(REC, OUT, ensure_ascii=False, indent=1)
    OUT.close()
    print("verdict=%s paths=%d out=k138_%s.json" % (verdict, len(REC["paths"]), TAG))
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
        return {"ok": False, "raw": body[:400]}


def agent_alive():
    try:
        with urllib.request.urlopen(AGENT + "/", timeout=2.0) as r:
            return True, r.read().decode("utf-8", "replace")[:200]
    except Exception as e:
        return False, repr(e)[:120]


def peek(addr, n):
    try:
        r = post({"cmd": "peek", "addr": hex(int(addr)), "len": str(int(n))}, timeout=12.0)
    except Exception:
        return b""
    hx = r.get("hex") or ""
    if not hx:
        return b""
    try:
        return bytes.fromhex(hx)
    except Exception:
        return b""


def q(b, off):
    return int.from_bytes(b[off:off + 8], "little") if off + 8 <= len(b) else None


def i32(b, off):
    return int.from_bytes(b[off:off + 4], "little", signed=True) if off + 4 <= len(b) else None


def read_str(addr, maxlen=512):
    b = peek(addr, 0x20 + 2 * min(maxlen, 400))
    if len(b) < 0x20:
        return None
    ln = i32(b, 0x10)
    if ln is None or ln < 0 or ln > maxlen:
        return None
    raw = b[0x14:0x14 + 2 * ln]
    if len(raw) != 2 * ln:
        return None
    try:
        s = raw.decode("utf-16-le")
    except Exception:
        return None
    if not s:
        return ""
    if sum(1 for ch in s if ch.isprintable()) < max(1, int(0.9 * len(s))):
        return None
    return s


# ---------- 0 等 agent ----------
end = time.time() + max(WAIT, 0.5)
while True:
    ok, info = agent_alive()
    if ok:
        log("agent alive", root=info)
        break
    if time.time() > end:
        log("agent 不可用 → blocked", err=info)
        finish("blocked")
    time.sleep(1.5)

# ---------- 1 采样 ----------
for it in range(max(LOOP, 1)):
    if it:
        time.sleep(INTERVAL)
    try:
        st = post({"cmd": "statics", "ns": NS, "name": CLS}, timeout=45.0)
    except Exception as e:
        log("statics 失败", err=repr(e)[:160])
        continue
    log("statics", got=list(st.keys())[:10])
    REC["raw"]["statics_%d" % it] = st

    streams = None
    dumps = []
    for k in ("fields", "statics", "items", "list", "data"):
        v = st.get(k)
        if isinstance(v, list):
            dumps.extend(v)
        elif isinstance(v, dict):
            dumps.append(v)
    for d in dumps:
        if isinstance(d, dict) and "Streams" in str(d.get("name", "")):
            val = d.get("value") or d.get("ptr") or d.get("addr")
            try:
                streams = int(str(val), 0)
            except Exception:
                streams = None
            log("m_Streams 字段", value=str(val))
    if not streams:
        # agent 的 statics 把成员清单塞在 "raw" 字符串里（本轮实测）→ 兼顾两种形态
        txt = st.get("raw") if isinstance(st.get("raw"), str) else json.dumps(st, ensure_ascii=False)
        m = re.search(r'"m_Streams"\s*:\s*"(0x[0-9a-fA-F]+)"', txt)
        if m:
            streams = int(m.group(1), 16)
            log("m_Streams 字段(raw 文本)", value=m.group(1))
    if not streams:
        seg = json.dumps(st, ensure_ascii=False)
        k = seg.find("Streams")
        log("m_Streams 未取到指针", seg=seg[max(0, k - 40):k + 160] if k >= 0 else seg[:200])
        continue

    lb = peek(streams, 0x28)
    items = q(lb, 0x10)
    size = i32(lb, 0x18)
    log("m_Streams", ptr=hex(streams), items=(hex(items) if items else None), size=size)
    if not items or not size or size < 0 or size > 64:
        log("列表为空 / 结构不符 → 本轮跳过")
        continue

    ab = peek(items, 0x20 + size * 8)
    if len(ab) < 0x20 + size * 8:
        log("items 数组读不全", got=len(ab))
        continue
    for n in range(size):
        ob = q(ab, 0x20 + n * 8)
        if not ob:
            continue
        hdr = peek(ob, 0x60)
        if len(hdr) < 0x20:
            log("元素不可读", n=n, addr=hex(ob))
            continue
        klass = q(hdr, 0)
        found = {}
        for off in PATH_OFFS:
            p = q(hdr, off)
            if not p:
                continue
            s = read_str(p)
            if s:
                found["0x%02x" % off] = s
        rec = {"n": n, "obj": hex(ob), "klass": (hex(klass) if klass else None), "paths": found}
        REC["paths"].append(rec)
        log("stream", **rec)

matched = [p for p in REC["paths"] if any(any(t in s for t in TARGET_SUBSTR) for s in p["paths"].values())]
REC["matched"] = matched
if matched:
    finish("found")
if REC["paths"]:
    finish("paths_only")
finish("empty")
