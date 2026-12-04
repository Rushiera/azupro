# -*- coding: utf-8 -*-
"""k140_cls：把 `m_Streams` 4 个对象的**类名**定死，并抓 `invoke get_path` / `getfield` 的原始回执。

背景（2026-12-04 20:2x 实测）：k139 已拿到
  `m_Streams` → `List`（items 非空 · size=4）· 4 个元素 klass 全 = **0x40fe3450**（同一实现类）
  但 `getfield`（LittleEndianStream / NormalFileStream × 3 种字段名）与 `invoke get_path` 都没拿到 path ⇒
  要么类名不对，要么命令参数形态不对。本脚本先**不猜**：
    ① `scan keyword=<frag>` 全量落盘 → 用 klass 值反查类名（判据：items[].ptr == 0x40fe3450）
    ② 直接打 `invoke` / `getfield`，把 **原始回执**（含错误码）打出来

用法：py-run k140_cls.py [--klass 0x40fe3450] [--obj 0x2c0277410] [--tag 名]
产物：run/k140_<tag>.json
判据：① 命中 ptr 相等即定类名 ② 回执里有 ok/ret/error 之一即说明命令形态对或错（错也记）
"""
import json
import os
import sys
import time
import urllib.request

AGENT = "http://127.0.0.1:18781"
RUN = os.path.dirname(os.path.abspath(__file__))
NS = "Azur.Core.MMap"
T0 = time.time()
KLASS = "0x40fe3450"
OBJ = None
TAG = time.strftime("%H%M%S")
argv = sys.argv[1:]
i = 0
while i < len(argv):
    if argv[i] == "--klass" and i + 1 < len(argv):
        KLASS = argv[i + 1]; i += 2
    elif argv[i] == "--obj" and i + 1 < len(argv):
        OBJ = argv[i + 1]; i += 2
    elif argv[i] == "--tag" and i + 1 < len(argv):
        TAG = argv[i + 1]; i += 2
    else:
        i += 1

REC = {"tag": TAG, "klass": KLASS, "obj": OBJ, "steps": [], "classes": [], "responses": {}}
OUT = open(os.path.join(RUN, "k140_%s.json" % TAG), "w", encoding="utf-8")


def log(msg, **kw):
    o = {"t": round(time.time() - T0, 2), "msg": msg}
    o.update(kw)
    REC["steps"].append(o)
    print("[%5.2fs] %s %s" % (time.time() - T0, msg, json.dumps(kw, ensure_ascii=False)[:400]), flush=True)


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


# ---------- 1 类名反查 ----------
want = int(KLASS, 16)
for frag in ("Stream", "MMap", "Endian", "Azur"):
    try:
        r = post({"cmd": "scan", "keyword": frag}, timeout=40.0)
    except Exception as e:
        log("scan 失败", frag=frag, err=repr(e)[:120])
        continue
    items = r.get("items") or []
    log("scan", frag=frag, total=r.get("total"), got=len(items))
    hit = [it for it in items if str(it.get("ptr", "")).lower() in (KLASS.lower(), hex(want))]
    if hit:
        log("KLASS 命中", frag=frag, hit=hit)
    REC["classes"].append({"frag": frag, "total": r.get("total"), "items": items})

# ---------- 2 命令形态探针 ----------
probes = [
    ("invoke_getpath_LES", {"cmd": "invoke", "ns": NS, "name": "LittleEndianStream",
                            "method": "get_path", "obj": OBJ}),
    ("invoke_getpath_NFS", {"cmd": "invoke", "ns": NS, "name": "NormalFileStream",
                            "method": "get_path", "obj": OBJ}),
    ("getfield_LES_path", {"cmd": "getfield", "ns": NS, "name": "LittleEndianStream",
                           "field": "path", "obj": OBJ}),
    ("getfield_LES_bp", {"cmd": "getfield", "ns": NS, "name": "LittleEndianStream",
                         "field": "<path>k__BackingField", "obj": OBJ}),
    ("invoke_getcontent_LES", {"cmd": "invoke", "ns": NS, "name": "LittleEndianStream",
                               "method": "get_contentStartPosition", "obj": OBJ}),
    ("methods_LES", {"cmd": "methods", "ns": NS, "name": "LittleEndianStream"}),
]
if not OBJ:
    probes = [p for p in probes if "obj" not in (p[1] or {})]

for name, body in probes:
    try:
        r = post(body, timeout=25.0)
    except Exception as e:
        REC["responses"][name] = {"err": repr(e)[:160]}
        log("probe", name=name, err=repr(e)[:160])
        continue
    REC["responses"][name] = r
    brief = {k: r.get(k) for k in ("ok", "ret", "ret_type", "value", "error", "msg", "count") if k in r}
    if "items" in r:
        brief["items_n"] = len(r["items"])
        brief["items_head"] = r["items"][:6]
    log("probe", name=name, brief=brief)

# invoke 的结果在 invout
try:
    o = post({"cmd": "invout"}, timeout=15.0)
    REC["responses"]["invout"] = o
    log("invout", brief={k: o.get(k) for k in ("ok", "ret", "ret_type", "exc", "method", "value") if k in o})
except Exception as e:
    log("invout 失败", err=repr(e)[:120])

json.dump(REC, OUT, ensure_ascii=False, indent=1)
OUT.close()
print("out=k140_%s.json" % TAG)
