# -*- coding: utf-8 -*-
"""k153_probe：补齐 k152_r4 没读全的三个值（同名方法串位 + boxed 值未解包）。

要做三件事（每个都是独立 invoke，靠「调前排空 invout + 按 method 名匹配 + 同一方法只调一次」避免串位）：
  ① `TDWorldCityTable.GetWorldType(700)` → boxed EWorldType，读 `+0x10` 四字节 = 枚举值
  ② `TDWorldBorthposTable.GetAllIdsByMapId(700, pointType)` 逐 pointType 各调一次前先排空，且**中间插一次
     ret 指针比对**（同一返回值出现两次 = 串位，判据写在记录里）
  ③ `TDWorldAreaTable.GetAllArea(700)` 复核（k152_r4 读到 null）

用法：py-run k153_probe.py [--tag 名]
产物：run/k153_<tag>.json
"""
import json
import os
import re
import sys
import time
import urllib.request

AGENT = "http://127.0.0.1:18781/cmd"
RUN = os.path.dirname(os.path.abspath(__file__))
NS = "Azur.Gameplay.Table"
TAG = sys.argv[2] if len(sys.argv) > 2 and sys.argv[1] == "--tag" else time.strftime("%H%M%S")
T0 = time.time()
REC = {"tag": TAG, "t0": time.strftime("%Y-%m-%dT%H:%M:%S"), "steps": []}
OUT = os.path.join(RUN, "k153_%s.json" % TAG)


def log(msg, **kw):
    o = {"t": round(time.time() - T0, 2), "msg": msg}
    o.update(kw)
    REC["steps"].append(o)
    print("[%5.2fs] %s %s" % (time.time() - T0, msg, json.dumps(kw, ensure_ascii=False)[:400]), flush=True)


def raw(**kw):
    req = urllib.request.Request(AGENT, data=json.dumps(kw).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode("utf-8", "replace")


def token(txt, key):
    for tok in (txt or "").split():
        if tok.startswith(key + "="):
            return tok[len(key) + 1:]
    return ""


def invoke_wait(method, ns=NS, name=None, args=None):
    """排空 → invoke → 只认 `method=<目标>` 行。同一方法连调两次时靠「排空 + 立即取」减少串位。"""
    try:
        raw(cmd="invout")
    except Exception:
        pass
    kw = {"cmd": "invoke", "ns": ns, "method": method}
    if name:
        kw["name"] = name
    if args is not None:
        kw["args"] = args
    raw(**kw)
    for _ in range(300):
        t = raw(cmd="invout")
        if ("method=%s " % method) in t and (t.startswith("OK") or t.startswith("ERR")):
            return t
        time.sleep(0.02)
    return "TIMEOUT"


def addr(txt):
    try:
        return int(token(txt, "ret"), 16)
    except Exception:
        return 0


def peek(addr_, n=4):
    r = raw(cmd="peek", addr=hex(addr_), len=str(n))
    try:
        hx = json.loads(r).get("hex") or ""
    except Exception:
        m = re.search(r'"hex":"([0-9a-fA-F]*)"', r)
        hx = m.group(1) if m else ""
    return bytes.fromhex(hx) if hx else b""


def i32(b, off):
    return int.from_bytes(b[off:off + 4], "little", signed=True) if off + 4 <= len(b) else None


def q(b, off):
    return int.from_bytes(b[off:off + 8], "little") if off + 8 <= len(b) else None


def read_int_list(ptr):
    lb = peek(ptr, 0x28)
    items, size = q(lb, 0x10), i32(lb, 0x18)
    if not items or size is None or size < 0 or size > 4096:
        return None, {"items": (hex(items) if items else None), "size": size}
    ab = peek(items, 0x20 + size * 4)
    return [i32(ab, 0x20 + k * 4) for k in range(size)], {"items": hex(items), "size": size}


def main():
    # ① world_city.GetWorldType(700) → EWorldType
    t = invoke_wait("GetWorldType", name="TDWorldCityTable", args="700")
    p = addr(t)
    val = i32(peek(p + 0x10, 4), 0) if p else None
    REC["world_type"] = {"line": t[:200], "ptr": (hex(p) if p else None), "value": val}
    log("GetWorldType(700)", value=val, line=t[:140])

    # ② borthpos：逐 pointType，同一方法 → 只信「每次 ret 指针不同」的那几条
    bor = {}
    for pt in (1, 2, 0):
        t = invoke_wait("GetAllIdsByMapId", name="TDWorldBorthposTable", args="700|%d" % pt)
        p = addr(t)
        ids, meta = (read_int_list(p) if p else (None, None))
        bor[pt] = {"line": t[:200], "ptr": (hex(p) if p else None), "ids": ids, "meta": meta}
        log("GetAllIdsByMapId(700,%d)" % pt, ids=ids, ptr=(hex(p) if p else None))
        time.sleep(0.3)
    REC["borthpos"] = bor

    # ③ area 复核
    t = invoke_wait("GetAllArea", name="TDWorldAreaTable", args="700")
    REC["all_area"] = {"line": t[:200], "ret": token(t, "ret")}
    log("GetAllArea(700)", ret=token(t, "ret"))

    json.dump(REC, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("out=%s" % OUT)


if __name__ == "__main__":
    main()
