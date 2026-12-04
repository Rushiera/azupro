# -*- coding: utf-8 -*-
"""k137_streams：读 `Azur.Core.MMap.MemoryMapHelper.m_Streams` 的 key（todo §九 #99）。

观察目标（一句话）：`m_Streams` 是 `Dictionary<string, IMMapViewStream>`（count=4），
它的 4 个 key 里若出现 `Config/NewTableMMap/table_data.bytes`，即可指认承载表数据的 raw 文件。

为什么不能只读一个偏移：IL2CPP 的 `Dictionary<TKey,TValue>` 字段布局随泛型与实际实现变化，
`Entry` 步长也随 TKey/TValue 对齐变化。所以本脚本**不假设布局**：
  Phase 1  读 statics/peek 拿到 m_Streams 指针，并打印字典对象 raw（0x100 B）
  Phase 2  在字典对象 + 0x200 内逐 qword 找「数组对象」（首 8 = klass · 次 8 = 0 · +24 int32 = length）
  Phase 3  对每个数组候选，从 +0x20 起按 8 字节对齐逐个 qword 当「字符串指针」探测
           （string 对象：+16 int32 = length，+20 起 UTF-16 可打印）→ 收集全部可疑 key
  Phase 4  对字典对象自身 0x200 内也做一遍同样的字符串探测（兜底：entries 内联 / 字段直挂）

三态判据（跑之前写死）：
  A key 命中 `table_data.bytes`（或 `NewTable`）→ 打印含该串的候选 + 其所在地址链，判 `found`
  B 读到 key 但都不含目标串          → `keys_only`（把 4 个真实 key 全列出来，也是有效结论）
  C 拿不到 m_Streams / 无字符串命中    → `blocked` / `no_hit`（不写「没有」，写「未取到」）

用法（脚本只跑一次 ~5-15 s，不占长轮）：py-run k137_streams.py [--wait 秒] [--tag 名]
产物：run/k137_<tag>.json（raw + 候选全集，供离线复算）
前置：游戏已起、agent 18781 活（阶段不限；表未加载时 m_Streams 为 0/空，脚本会等）
"""
import json
import os
import sys
import time
import urllib.request

AGENT = "http://127.0.0.1:18781"
RUN = os.path.dirname(os.path.abspath(__file__))
NS = "Azur.Core.MMap"
CLS = "MemoryMapHelper"
TARGET_SUBSTR = ("table_data", "NewTable", "NewTableMMap", "table")
T0 = time.time()

WAIT = 0.0
TAG = time.strftime("%H%M%S")
argv = sys.argv[1:]
i = 0
while i < len(argv):
    if argv[i] == "--wait" and i + 1 < len(argv):
        WAIT = float(argv[i + 1]); i += 2
    elif argv[i] == "--tag" and i + 1 < len(argv):
        TAG = argv[i + 1]; i += 2
    else:
        i += 1

OUT = open(os.path.join(RUN, "k137_%s.json" % TAG), "w", encoding="utf-8")
REC = {"tag": TAG, "t0": time.strftime("%Y-%m-%dT%H:%M:%S"), "steps": [], "keys": [], "raw": {}}


def log(msg, **kw):
    o = {"t": round(time.time() - T0, 2), "msg": msg}
    o.update(kw)
    REC["steps"].append(o)
    print("[%6.2fs] %s %s" % (time.time() - T0, msg, json.dumps(kw, ensure_ascii=False)[:400]), flush=True)


def post(obj, timeout=20.0):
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
        return False, repr(e)[:160]


def peek(addr, n):
    """返回 bytes（失败返回 b''）。"""
    try:
        r = post({"cmd": "peek", "addr": hex(int(addr)), "len": str(int(n))}, timeout=15.0)
    except Exception:
        return b""
    hx = r.get("hex") or r.get("data") or ""
    if not hx:
        return b""
    try:
        return bytes.fromhex(hx)
    except Exception:
        return b""


def q(b, off):
    if off + 8 > len(b):
        return None
    return int.from_bytes(b[off:off + 8], "little")


def i32(b, off):
    if off + 4 > len(b):
        return None
    return int.from_bytes(b[off:off + 4], "little", signed=True)


def u32(b, off):
    if off + 4 > len(b):
        return None
    return int.from_bytes(b[off:off + 4], "little")


def read_str(addr, maxlen=400):
    """string 对象：+16 = length(int32)，+20 起 UTF-16LE。"""
    b = peek(addr, 0x20 + 2 * min(maxlen, 512))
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
    printable = sum(1 for ch in s if ch.isprintable() or ch in "\t")
    if printable < max(1, int(0.9 * len(s))):
        return None
    return s


def looks_like_array(addr):
    """数组对象：首 8 = klass 指针（落在可执行/元数据区间），次 8 = monitor(0)，+24 int32 = length。"""
    if addr is None or addr < 0x10000:
        return None
    b = peek(addr, 0x30)
    if len(b) < 0x30:
        return None
    kl = q(b, 0)
    mon = q(b, 8)
    ln = i32(b, 0x18)
    if not kl or kl < 0x10000:
        return None
    if mon != 0:
        return None
    if ln is None or ln < 0 or ln > 200000:
        return None
    return {"addr": addr, "klass": kl, "length": ln, "raw0": b[:0x30].hex()}


# ---------------- 0 等 agent ----------------
deadline = time.time() + max(WAIT, 1.0)
alive = False
while time.time() < deadline:
    ok, info = agent_alive()
    if ok:
        alive = True
        log("agent alive", root=info)
        break
    time.sleep(1.0)
if not alive:
    ok, info = agent_alive()
    if not ok:
        log("agent 不可用 → blocked", err=info)
        REC["verdict"] = "blocked"
        json.dump(REC, OUT, ensure_ascii=False, indent=1)
        OUT.close()
        sys.exit(2)

# ---------------- 1 statics / fields ----------------
st = post({"cmd": "statics", "ns": NS, "name": CLS}, timeout=20.0)
log("statics", got=list(st.keys())[:8])
REC["raw"]["statics"] = st
fd = post({"cmd": "fields", "ns": NS, "name": CLS}, timeout=20.0)
REC["raw"]["fields"] = fd
log("fields", got=list(fd.keys())[:8])

streams_ptr = None
dumps = []
for key in ("fields", "statics", "items", "list", "data"):
    v = st.get(key)
    if isinstance(v, list):
        dumps.extend(v)
    elif isinstance(v, dict):
        dumps.append(v)
for it in dumps:
    if not isinstance(it, dict):
        continue
    nm = str(it.get("name") or it.get("field") or "")
    if "Streams" in nm:
        val = it.get("value") or it.get("ptr") or it.get("addr")
        try:
            streams_ptr = int(str(val), 0)
        except Exception:
            streams_ptr = None
        log("m_Streams 字段", name=nm, value=str(val))
if streams_ptr is None:
    # 兜底：在 statics 的文本里找 m_Streams 后面最近的 0x 串
    txt = json.dumps(st, ensure_ascii=False)
    idx = txt.find("Streams")
    if idx >= 0:
        seg = txt[idx:idx + 200]
        REC["raw"]["streams_seg"] = seg
        log("statics 原文片段", seg=seg[:200])

if not streams_ptr:
    log("m_Streams 指针未取到 → 表可能未加载（m_ReadFromMemory/懒初始化）→ blocked")
    REC["verdict"] = "blocked"
    json.dump(REC, OUT, ensure_ascii=False, indent=1)
    OUT.close()
    sys.exit(3)

log("m_Streams", ptr=hex(streams_ptr))

# ---------------- 2 字典对象 raw ----------------
db = peek(streams_ptr, 0x100)
REC["raw"]["dict"] = db.hex()
log("dict raw", n=len(db))
if len(db) < 0x20:
    log("字典对象不可读 → blocked")
    REC["verdict"] = "blocked"
    json.dump(REC, OUT, ensure_ascii=False, indent=1)
    OUT.close()
    sys.exit(4)

# 字典自身 count 候选（int32 值恰为 0..64 的偏移）
cnt_cands = []
for off in range(0, len(db) - 4, 4):
    v = i32(db, off)
    if v is not None and 0 <= v <= 64:
        cnt_cands.append({"off": hex(off), "v": v})
REC["raw"]["count_cands"] = cnt_cands
log("count 候选", n=len(cnt_cands), first=cnt_cands[:8])

# ---------------- 3 找数组对象（字典 0x200 内的 qword） ----------------
arrays = []
for off in range(0, 0x100, 8):
    a = q(db, off)
    info = looks_like_array(a)
    if info:
        info["from_off"] = hex(off)
        arrays.append(info)
        log("数组候选", from_off=hex(off), addr=hex(a), length=info["length"])
REC["raw"]["arrays"] = arrays

# ---------------- 4 在数组内探测 string 指针 ----------------
hits = []


for arr in arrays:
    base = arr["addr"]
    ln = arr["length"]
    # 元素区最坏按 0x40 步长取，覆盖 24/32/40 三种 Entry 布局
    span = min(0x20 + max(ln, 4) * 0x40, 0x2000)
    blk = peek(base, span)
    if len(blk) < 0x20:
        log("数组不可读", addr=hex(base))
        continue
    log("数组内容", addr=hex(base), length=ln, got=len(blk))
    for off in range(0x20, len(blk) - 8, 8):
        a = q(blk, off)
        if a is None or a < 0x10000:
            continue
        s = read_str(a)
        if s is None:
            continue
        if s.strip() == "":
            continue
        rec = {"via_array": hex(base), "elem_off": hex(off), "str_addr": hex(a), "s": s}
        hits.append(rec)
        log("STR", **{k: rec[k] for k in ("elem_off", "str_addr", "s")})

# 兜底：字典对象自身内部也探测一遍
for off in range(0, len(db) - 8, 8):
    a = q(db, off)
    if a is None or a < 0x10000:
        continue
    s = read_str(a)
    if s is None or s.strip() == "":
        continue
    rec = {"via_array": "dict", "elem_off": hex(off), "str_addr": hex(a), "s": s}
    hits.append(rec)
    log("STR(dict)", **{k: rec[k] for k in ("elem_off", "str_addr", "s")})

REC["keys"] = hits
matched = [h for h in hits if any(sub in h["s"] for sub in TARGET_SUBSTR)]
REC["matched"] = matched

if matched:
    REC["verdict"] = "found"
    log("命中目标串", n=len(matched), sample=matched[0]["s"])
elif hits:
    REC["verdict"] = "keys_only"
    log("只读到候选串（无目标子串）", n=len(hits), uniq=sorted({h["s"] for h in hits})[:20])
else:
    REC["verdict"] = "no_hit"
    log("未读到任何字符串指针")

json.dump(REC, OUT, ensure_ascii=False, indent=1)
OUT.close()
print("verdict=%s keys=%d matched=%d out=k137_%s.json" % (REC["verdict"], len(hits), len(matched), TAG))
