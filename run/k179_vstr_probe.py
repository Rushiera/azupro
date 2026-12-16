# -*- coding: utf-8 -*-
"""k179：运行时 VString 链路探针（#126 真实 spawn 的前置：把 VString key 解成字符串）。

背景（离线已确定）：
  · vstring 容器 = StreamingAssets/.res/raw_base_package/sgxxa7se87k97fk2wumbma.r（129.5 MB）
    content 头 24 B = totalBytes=30,451,624 / start=4120 / offPos=4144 / hashPos=6,701,420 /
                      buckets=1,674,319 / stringsCount=1,631,807
  · 表里 string 列 = VString{int key}（dump.cs 3248968：VString 只有 key 字段，InvalidKey=0）
  · 要拿「key → 字符串」的最后一步：offset 表位置未定（静态两解都不闭合）

本探针要一次拿到三件：
  S0 VString 相关类清单（cls/asm/ptr）
  S1 VString.get_Invalid → boxed 布局（key @ +16）
  S2 VString.ToExistedVString(已知串) → 已知串的 key（验证 key 空间）
  S3 VString.get_value(obj=boxed+16 或 boxed) → 字符串（验证 obj 语义）
  S4 scanmem 找 VStringPool 实例 → stringWR(0x18) → peek 4 字段（拿到 offset 表位置）
  S5 若 S4 成功：invoke VStringWR.GetString(key) → 直接出字符串

用法：py-run workspace:azupro/raw/azupro/run/k179_vstr_probe.py
"""
import json
import os
import re
import sys
import time
import urllib.request

AGENT = "http://127.0.0.1:18781/cmd"
RUN = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(RUN, "k179_result.json")
REC = {"steps": {}}

KNOWN = "Play_VO_CommonTone_Doubt_01_700175"


def post(obj, timeout=20.0):
    data = json.dumps(obj).encode("utf-8")
    req = urllib.request.Request(AGENT, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read().decode("utf-8", "replace")
    try:
        return json.loads(body)
    except Exception:
        return {"ok": False, "raw": body[:300]}


def log(sec, k, v):
    REC["steps"].setdefault(sec, {})[k] = v
    print("[%s] %s = %s" % (sec, k, json.dumps(v, ensure_ascii=False)[:400]), flush=True)


def peek(addr, n):
    n = min(int(n), 128)
    if addr % 8 != 0:
        raise RuntimeError("unaligned peek 0x%x" % addr)
    r = post({"cmd": "peek", "addr": hex(addr), "len": str(n)})
    hx = r.get("hex")
    if not hx:
        m = re.search(r'"hex":"([0-9a-fA-F]*)"', str(r.get("raw", "")))
        hx = m.group(1) if m else ""
    if not hx:
        raise RuntimeError("peek fail 0x%x: %s" % (addr, str(r)[:120]))
    return bytes.fromhex(hx)


def u32(b, off=0):
    return int.from_bytes(b[off:off + 4], "little")


def u64(b, off=0):
    return int.from_bytes(b[off:off + 8], "little")


def invoke_wait(ns, name, method, obj=0, args="", tries=2, wait_s=20.0):
    for _ in range(tries):
        try:
            post({"cmd": "invout"}, timeout=8.0)
        except Exception:
            pass
        try:
            post({"cmd": "invoke", "ns": ns, "name": name, "method": method,
                  "obj": (hex(obj) if obj else ""), "args": args}, timeout=20.0)
        except Exception as e:
            return "ERR_POST %s" % str(e)[:80]
        t0 = time.time()
        while time.time() - t0 < wait_s:
            try:
                r = post({"cmd": "invout"}, timeout=8.0)
            except Exception:
                time.sleep(0.2)
                continue
            st = str(r.get("state", ""))
            if st not in ("running", "idle", ""):
                return r
            if r.get("ok") and r.get("ret") is not None and st == "":
                return r
            time.sleep(0.2)
    return "ERR_TIMEOUT"


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    # 等 agent 起来（最多 120 s）：18781 有 HTTP 200 即算活（info 不是合法 cmd）
    t0 = time.time()
    alive = False
    while time.time() - t0 < 120:
        try:
            r = post({"cmd": "statics", "ns": "", "name": "VString"}, timeout=5.0)
            if "error" in r or r.get("ok") is not None:
                print("[wait] agent alive (probe=%s)" % json.dumps(r, ensure_ascii=False)[:120], flush=True)
                alive = True
                break
        except Exception:
            time.sleep(2)
    if not alive:
        print("[wait] agent NOT alive in 120s", flush=True)
        return

    # S0 类清单
    try:
        r = post({"cmd": "scan", "keyword": "VString"})
        REC["scan_vstring"] = r
        items = r.get("items") or r.get("results") or []
        print("[S0] scan VString items=%d" % (len(items) if isinstance(items, list) else -1), flush=True)
        if isinstance(items, list):
            for it in items[:20]:
                print("   ", json.dumps(it, ensure_ascii=False)[:200], flush=True)
    except Exception as e:
        print("[S0] ERR %s" % str(e)[:200], flush=True)

    # S1 get_Invalid
    r = invoke_wait("", "VString", "get_Invalid", args="")
    log("S1", "get_Invalid", r if isinstance(r, str) else {k: r.get(k) for k in ("ok", "ret", "exc", "hdr")})
    boxed = 0
    if isinstance(r, dict) and r.get("ret"):
        boxed = int(str(r["ret"]), 16) if str(r["ret"]).startswith("0x") else int(r["ret"])
        try:
            b = peek(boxed + 8, 32)
            log("S1", "boxed_head", b.hex(" "))
            log("S1", "key@+16", u32(b, 8))
        except Exception as e:
            log("S1", "peek_err", str(e)[:120])

    # S2 ToExistedVString
    r2 = invoke_wait("", "VString", "ToExistedVString", args="str:" + KNOWN)
    log("S2", "ToExistedVString", r2 if isinstance(r2, str) else {k: r2.get(k) for k in ("ok", "ret", "exc", "hdr")})
    bv = 0
    key_known = None
    if isinstance(r2, dict) and r2.get("ret"):
        bv = int(str(r2["ret"]), 16) if str(r2["ret"]).startswith("0x") else int(r2["ret"])
        try:
            b = peek(bv + 8, 32)
            log("S2", "boxed_head", b.hex(" "))
            key_known = u32(b, 8)
            log("S2", "key@+16", key_known)
        except Exception as e:
            log("S2", "peek_err", str(e)[:120])

    # S3 get_value（两种 obj 语义都试）
    if bv:
        for label, objv in (("obj=boxed+16", bv + 16), ("obj=boxed", bv)):
            r3 = invoke_wait("", "VString", "get_value", obj=objv)
            log("S3", label, r3 if isinstance(r3, str) else {k: r3.get(k) for k in ("ok", "ret", "exc", "hdr")})

    # S4 scanmem 找 VStringPool 实例
    try:
        r = post({"cmd": "scan", "keyword": "VStringPool"})
        REC["scan_pool"] = r
        print("[S4] scan VStringPool = %s" % json.dumps(r, ensure_ascii=False)[:300], flush=True)
        items = r.get("items") or []
        klass = None
        for it in items:
            if isinstance(it, dict) and str(it.get("cls", "")).endswith("VStringPool"):
                klass = it.get("ptr")
                break
        log("S4", "klass", klass)
        if klass:
            r = post({"cmd": "scanmem", "type": "qword", "value": klass})
            REC["scanmem_pool"] = r
            print("[S4] scanmem pool klass = %s" % json.dumps(r, ensure_ascii=False)[:300], flush=True)
    except Exception as e:
        print("[S4] ERR %s" % str(e)[:200], flush=True)

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(REC, f, ensure_ascii=False, indent=1)
    print("WROTE %s" % OUT, flush=True)


if __name__ == "__main__":
    main()
