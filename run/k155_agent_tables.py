# -*- coding: utf-8 -*-
"""k155：精简上机探针（替代 k150 的重项顺序）
S0  MMapEncrypter 静态字段区 → s_AesKey / s_AesIv（#102 离线解容器前置，最贵最靠前）
S1  TableMgr.m_TableCacheDict → get_Item("scene_mode"/"SceneMode"/"sceneMode")
    → reader 对象 → GetRowCount()（#116 行数；IDataStreamReader 接口 slot2）
S2  AzurWorld.get_Instance → OnlineMode / IsMulitPlayerOnlineMode / CurWorldId（#115）
S3  AzurAssets.CheckLocationValid / GetLocationPackage（#107 运行时面）
S4  BrgDataMgr.Get → getfield sceneLevels
不调用 GetTableOffset（上轮疑似整进程崩）；int 返回按原值记录，不当指针 peek。
用法：py-run workspace:azupro/raw/azupro/run/k155_agent_tables.py
"""
import json
import os
import re
import sys
import time
import urllib.request

AGENT = "http://127.0.0.1:18781/cmd"
RUN = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(RUN, "k155_result.json")
SCENELEVELS = "Scene/Standalone/StreamingScene/unity_home_pv_art/Visible/Brg/Data/sceneLevels.asset"
REC = {"steps": {}}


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
    print("[%s] %s = %s" % (sec, k, json.dumps(v, ensure_ascii=False)[:420]), flush=True)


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


def u64(b, off=0):
    return int.from_bytes(b[off:off + 8], "little")


def i32(b, off=0):
    return int.from_bytes(b[off:off + 4], "little", signed=True)


def plausible(p):
    return 0x10000 <= p < 0x7FFFFFFFFFFF


def invoke_wait(ns, name, method, obj=0, args="", tries=3):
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
        for _ in range(600):
            try:
                body = post({"cmd": "invout"}, timeout=8.0)
                t = json.dumps(body, ensure_ascii=False)
                raw = body.get("raw") if isinstance(body, dict) else None
                line = raw if isinstance(raw, str) and raw.startswith(("OK ", "ERR")) else t
                if line.startswith("ERR"):
                    return line
                if line.startswith("OK ") and ("method=%s " % method) in line:
                    return line
            except Exception:
                pass
            time.sleep(0.02)
    return "TIMEOUT"


def ret_tokens(line):
    d = {}
    for tok in line.split():
        if "=" in tok:
            k, v = tok.split("=", 1)
            d[k] = v
    return d


def as_int_or_ptr(line):
    """int/bool 返回：agent 直接给 0x<数值>；boxed 返回：ret 是堆指针。"""
    r = ret_tokens(line).get("ret", "")
    try:
        v = int(r, 16)
    except Exception:
        return None, None
    if 0x10000000 <= v < 0x7FFFFFFFFFFF:  # 堆指针量级
        return ("ptr", v)
    return ("raw", v)


def read_il2cpp_string(p):
    if not plausible(p):
        return ""
    b = peek(p, 0x18 + 2 * 80)
    ln = i32(b, 0x10)
    if ln < 0 or ln > 200:
        raise RuntimeError("bad string len %d" % ln)
    return b[0x14:0x14 + 2 * ln].decode("utf-16-le", "replace")


SCAN = {}


def scan(kw):
    if kw in SCAN:
        return SCAN[kw]
    try:
        r = post({"cmd": "scan", "keyword": kw}, timeout=40.0)
    except Exception as e:
        r = {"items": [], "err": str(e)[:120]}
    SCAN[kw] = r.get("items") or []
    return SCAN[kw]


def klass_name(ptr):
    v = hex(ptr).lower()
    for kw in ("Stream", "Reader", "Table", "Data", "MMap", "Encrypt"):
        for it in scan(kw):
            if str(it.get("ptr", "")).lower() == v:
                return it.get("cls"), it.get("asm")
    return None, None


def split_cls(cls):
    if not cls:
        return "", ""
    if "." in cls:
        i = cls.rfind(".")
        return cls[:i], cls[i + 1:]
    return "", cls


def main():
    if post({"cmd": "ping"}).get("ok") is False:
        print("agent 未就绪")
        return 2

    # ---------------- S0 MMapEncrypter 静态字段
    try:
        klass = None
        for it in scan("MMapEncrypter"):
            if "MMapEncrypter" in json.dumps(it, ensure_ascii=False):
                klass = int(str(it.get("ptr")), 16)
                log("S0", "klass_item", it)
                break
        if klass:
            sf = u64(peek(klass + 0xB8, 8))
            log("S0", "static_fields", hex(sf))
            f = peek(sf, 0x18)
            kp, ip, pp = u64(f, 0), u64(f, 8), u64(f, 16)
            log("S0", "ptrs", {"s_AesKey": hex(kp), "s_AesIv": hex(ip), "EncryptKeysPath": hex(pp)})
            for tag, p, n in (("s_AesKey", kp, 32), ("s_AesIv", ip, 16)):
                if plausible(p):
                    h = peek(p, 0x20)
                    ln = u64(h, 0x18)
                    log("S0", tag, {"ptr": hex(p), "len": ln, "hex": peek(p + 0x20, max(8, n))[:n].hex()})
            if plausible(pp):
                try:
                    log("S0", "EncryptKeysPath", read_il2cpp_string(pp))
                except Exception as e:
                    log("S0", "EncryptKeysPath_err", str(e)[:100])
    except Exception as e:
        log("S0", "ERR", str(e)[:160])

    # ---------------- S1 表 reader 行数
    try:
        st = post({"cmd": "statics", "ns": "Azur.Gameplay.Core.Table", "name": "TableMgr"})
        raw = json.dumps(st, ensure_ascii=False)
        m = re.search(r'"m_TableCacheDict"\s*:\s*"(0x[0-9a-fA-F]+)"', raw)
        if not m:
            m = re.search(r'm_TableCacheDict\\?"\s*:\s*\\?"(0x[0-9a-fA-F]+)', raw)
        dict_p = int(m.group(1), 16) if m else 0
        log("S1", "m_TableCacheDict", hex(dict_p) if dict_p else "0")
        for tname in ("scene_mode", "SceneMode", "sceneMode"):
            line = invoke_wait("System.Collections.Generic", "Dictionary`2", "get_Item", dict_p, "str:%s" % tname)
            info = {"line": line[:220]}
            kind, v = as_int_or_ptr(line) if line.startswith("OK") else (None, None)
            info["ret_kind"] = kind
            info["ret"] = hex(v) if v is not None else None
            if kind == "ptr" and plausible(v):
                try:
                    kl = u64(peek(v, 8))
                    cls, asm = klass_name(kl)
                    info["klass"] = hex(kl)
                    info["cls"] = cls
                    if cls:
                        ns, nm = split_cls(cls)
                        for meth in ("GetRowCount", "get_hasIdList"):
                            t = invoke_wait(ns, nm, meth, v, "")
                            info[meth] = t[:200]
                        t = invoke_wait(ns, nm, "GetSchemeName", v, "")
                        info["GetSchemeName"] = t[:200]
                except Exception as e:
                    info["err"] = str(e)[:120]
            log("S1", "dict.get_Item(%s)" % tname, info)
            if info.get("cls"):
                break
    except Exception as e:
        log("S1", "ERR", str(e)[:160])

    # ---------------- S2 AzurWorld
    try:
        line = invoke_wait("Lens.Gameplay.Modules.Azur", "AzurWorld", "get_Instance", 0, "")
        kind, v = as_int_or_ptr(line)
        log("S2", "get_Instance", {"line": line[:200], "ret_kind": kind, "ret": hex(v) if v else None})
        if kind == "ptr" and v:
            for meth in ("get_OnlineMode", "get_IsMulitPlayerOnlineMode", "get_CurWorldId"):
                t = invoke_wait("Lens.Gameplay.Modules.Azur", "AzurWorld", meth, v, "")
                log("S2", meth, {"line": t[:200]})
    except Exception as e:
        log("S2", "ERR", str(e)[:160])

    # ---------------- S3 AzurAssets
    try:
        line = invoke_wait("Lens.Framework", "AzurAssets", "CheckLocationValid", 0, "str:%s" % SCENELEVELS)
        log("S3", "CheckLocationValid", {"line": line[:220]})
        line = invoke_wait("Lens.Framework", "AzurAssets", "GetLocationPackage", 0, "str:%s" % SCENELEVELS)
        info = {"line": line[:220]}
        kind, v = as_int_or_ptr(line)
        if kind == "ptr" and v:
            try:
                info["string"] = read_il2cpp_string(v)
            except Exception as e:
                info["str_err"] = str(e)[:80]
        log("S3", "GetLocationPackage", info)
    except Exception as e:
        log("S3", "ERR", str(e)[:160])

    # ---------------- S4 BrgDataMgr
    try:
        line = invoke_wait("AzurEngine.Streaming.BRG.FillAll", "BrgDataMgr", "Get", 0, "")
        kind, v = as_int_or_ptr(line)
        log("S4", "BrgDataMgr.Get", {"line": line[:200], "ret": hex(v) if v else None})
        if kind == "ptr" and v:
            for fld in ("sceneLevels", "_sceneLevelsHandle"):
                g = post({"cmd": "getfield", "ns": "AzurEngine.Streaming.BRG.FillAll",
                          "name": "BrgDataMgr", "field": fld, "obj": hex(v)})
                log("S4", fld, str(g)[:240])
    except Exception as e:
        log("S4", "ERR", str(e)[:160])

    json.dump(REC, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("saved", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
