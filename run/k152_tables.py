# -*- coding: utf-8 -*-
"""k152_tables：一次读完「进场景五组表值」里**运行时读得到的那几组**（todo §十二 #110）。

能读到的（都有静态具体方法 → agent invoke 可用）：
  · world_city：`TDWorldCityTable.GetWorldType(700)` → EWorldType（boxed int，agent ≥v16 读 +16）
  · game.HOME_ID：`TDGameTable.GetStringByDefaultStr("HOME_ID", "")` → string（peek 读 UTF-16）
  · world_area：`TDWorldAreaTable.GetAllArea(700)` → List<int>（List @+0x10 items / +0x18 size；int[] 元素 @+0x20）
  · world_borthpos：`TDWorldBorthposTable.GetAllIdsByMapId(700, pointType)` × pointType 0..3 → List<int>

读不到的（本轮实测口径，写进记录免得下次重试）：
  · scene_mode 行数据：`TDSceneMode` 是 struct，行只能经
    `TDBaseTable<TDataTable,TData,TKey>.GetData(TKey)` 拿 —— 泛型实例方法（RVA 在 GenericInstMethod 表，
    不在类的 method 表），`il2cpp_class_get_methods` 取不到 ⇒ agent invoke 必 `method_not_found`。
    替代：把 11055 的 mode 值当探针，客户端对无效值会打 `sceneMode不存在id为N的配置`。
  · world_city 行字段（type / enterPoint 等）：同上（struct + 泛型）。

用法：py-run k152_tables.py [--wait 秒] [--tag 名] [--map 700]
产物：run/k152_<tag>.json（含每条命令的原始回执，便于复核）
"""
import json
import os
import sys
import time
import urllib.request

AGENT = "http://127.0.0.1:18781"
RUN = os.path.dirname(os.path.abspath(__file__))
NS = "Azur.Gameplay.Table"
T0 = time.time()

WAIT, TAG, MAP = 0.0, time.strftime("%H%M%S"), 700
argv = sys.argv[1:]
i = 0
while i < len(argv):
    if argv[i] == "--wait" and i + 1 < len(argv):
        WAIT = float(argv[i + 1]); i += 2
    elif argv[i] == "--tag" and i + 1 < len(argv):
        TAG = argv[i + 1]; i += 2
    elif argv[i] == "--map" and i + 1 < len(argv):
        MAP = int(argv[i + 1]); i += 2
    else:
        i += 1

REC = {"tag": TAG, "t0": time.strftime("%Y-%m-%dT%H:%M:%S"), "map": MAP, "steps": [], "games": {}}
OUT = os.path.join(RUN, "k152_%s.json" % TAG)


def log(msg, **kw):
    o = {"t": round(time.time() - T0, 2), "msg": msg}
    o.update(kw)
    REC["steps"].append(o)
    print("[%5.2fs] %s %s" % (time.time() - T0, msg, json.dumps(kw, ensure_ascii=False)[:500]), flush=True)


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


def unwrap(resp):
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


def read_str(ptr, maxlen=256):
    """Il2CppString：+0x10 length(int32) / +0x14 UTF-16 chars。"""
    b = peek(ptr, 0x14 + min(maxlen, 256) * 2)
    ln = i32(b, 0x10)
    if ln is None or ln < 0 or ln > maxlen:
        return None, ln
    return b[0x14:0x14 + ln * 2].decode("utf-16-le", "replace"), ln


def read_int_list(ptr):
    """List<int>：对象 +0x10 = _items(int[])、+0x18 = _size；int[] 元素 @+0x20（每 4 字节）。"""
    lb = peek(ptr, 0x28)
    items, size = q(lb, 0x10), i32(lb, 0x18)
    if not items or size is None or size < 0 or size > 4096:
        return None, {"items": (hex(items) if items else None), "size": size}
    ab = peek(items, 0x20 + size * 4)
    vals = [i32(ab, 0x20 + k * 4) for k in range(size)]
    return vals, {"items": hex(items), "size": size}


_N = [0]


def invoke(ns, name, method, args=None, wait=6.0):
    """invoke 是异步的，且 `invout` 是**共享单槽**（判例 `invout 槽滞后`）：
    连发多次 invoke 时，先拿到的 invout 可能是上一次调用的结果 → 必须
    ① 调前先 invout 排空；② 只认 `method=<目标方法名>` 那一行。"""
    payload = {"cmd": "invoke", "ns": ns, "name": name, "method": method}
    if args is not None:
        payload["args"] = args
    _N[0] += 1
    tag = "inv%d" % _N[0]
    try:
        post({"cmd": "invout"}, timeout=5.0)
    except Exception:
        pass
    try:
        r1 = post(payload, timeout=20.0)
    except Exception as e:
        return {"tag": tag, "stage": "invoke", "err": repr(e)[:160]}
    end = time.time() + wait
    last = None
    while time.time() < end:
        try:
            r2 = post({"cmd": "invout"}, timeout=10.0)
        except Exception as e:
            last = {"err": repr(e)[:120]}
            time.sleep(0.2)
            continue
        txt = r2.get("raw") if isinstance(r2.get("raw"), str) else json.dumps(r2, ensure_ascii=False)
        last = r2
        if (("OK method=" + method + " ") in txt) or (("ERR" in txt) and (method in txt)):
            return {"tag": tag, "invoke": r1, "out": r2, "out_txt": txt[:400]}
        time.sleep(0.2)
    return {"tag": tag, "invoke": r1, "out": last, "timeout": True}


def parse_ret(txt):
    """从 `OK method=X argc=N ret_type=T ret=V exc=0x..` 取 ret 字段（十六进制指针或数值）。"""
    import re
    m = re.search(r"ret=([^\s]+)", txt or "")
    return m.group(1) if m else None


def main():
    end = time.time() + max(WAIT, 0.5)
    while True:
        try:
            with urllib.request.urlopen(AGENT + "/", timeout=2.0) as r:
                log("agent alive", root=r.read().decode("utf-8", "replace")[:160])
            break
        except Exception as e:
            if time.time() > end:
                REC["verdict"] = "blocked"
                json.dump(REC, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
                print("verdict=blocked agent 不可用: %r" % (e,))
                sys.exit(2)
            time.sleep(1.5)

    # 0 箱化读值自证：IsNullOrEmpty("") 必为 1（判例 2026-12-04_invoke-boxed-value-offset8）
    r = invoke("System", "String", "IsNullOrEmpty", "str:", wait=5.0)
    txt = r.get("out_txt", "")
    REC["selftest_isnullorempty"] = {"ret": parse_ret(txt), "txt": txt}
    log("selftest IsNullOrEmpty('')", ret=parse_ret(txt))

    # 1 方法面（记录方法名，确认静态方法存在；读不到不影响后续）
    for cls in ("TDWorldCityTable", "TDGameTable", "TDWorldAreaTable", "TDWorldBorthposTable", "TDSceneModeTable"):
        try:
            mr = post({"cmd": "methods", "ns": NS, "name": cls}, timeout=25.0)
            mtxt = mr.get("raw") if isinstance(mr.get("raw"), str) else json.dumps(mr, ensure_ascii=False)
            REC["games"].setdefault("methods", {})[cls] = mtxt[:1500]
            log("methods", cls=cls, n=len(mtxt))
        except Exception as e:
            log("methods fail", cls=cls, err=repr(e)[:120])

    # 2 world_city.GetWorldType(map)
    r = invoke(NS, "TDWorldCityTable", "GetWorldType", str(MAP), wait=6.0)
    t = r.get("out_txt", "")
    REC["world_type"] = {"map": MAP, "ret": parse_ret(t), "txt": t}
    log("GetWorldType", map=MAP, ret=parse_ret(t))

    # 3 game.HOME_ID（string → peek UTF-16）
    r = invoke(NS, "TDGameTable", "GetStringByDefaultStr", "str:HOME_ID", wait=6.0)
    t = r.get("out_txt", "")
    ret = parse_ret(t)
    val = None
    if ret and ret.startswith("0x") and ret != "0x0":
        val, ln = read_str(int(ret, 16))
        REC["home_id"] = {"ret": ret, "value": val, "len": ln, "txt": t}
    else:
        REC["home_id"] = {"ret": ret, "value": None, "txt": t}
    log("game.HOME_ID", ret=ret, value=REC["home_id"].get("value"))

    # 4 world_area.GetAllArea(map) → List<int>
    r = invoke(NS, "TDWorldAreaTable", "GetAllArea", str(MAP), wait=6.0)
    t = r.get("out_txt", "")
    ret = parse_ret(t)
    areas = None
    if ret and ret.startswith("0x") and ret != "0x0":
        areas, meta = read_int_list(int(ret, 16))
        REC["world_area"] = {"ret": ret, "areas": areas, "meta": meta, "txt": t}
    else:
        REC["world_area"] = {"ret": ret, "areas": None, "txt": t}
    log("GetAllArea", map=MAP, ret=ret, areas=(areas[:12] if areas else None))

    # 5 world_borthpos.GetAllIdsByMapId(map, pointType) × 0..3
    bor = {}
    for pt in (0, 1, 2, 3):
        r = invoke(NS, "TDWorldBorthposTable", "GetAllIdsByMapId", "%d|%d" % (MAP, pt), wait=6.0)
        t = r.get("out_txt", "")
        ret = parse_ret(t)
        ids = None
        if ret and ret.startswith("0x") and ret != "0x0":
            ids, meta = read_int_list(int(ret, 16))
            bor[pt] = {"ret": ret, "ids": ids, "meta": meta}
        else:
            bor[pt] = {"ret": ret, "ids": None, "txt": t[:200]}
        log("GetAllIdsByMapId", map=MAP, pointType=pt, ret=ret, ids=(ids[:12] if ids else None))
    REC["borthpos"] = bor

    # 6 泛型行读取探针（预期 method_not_found，记下来免得下次再试）
    for cls, mth, args in (("TDSceneModeTable", "GetInstance", "false"),
                           ("TDSceneModeTable", "GetData", "1"),
                           ("TDWorldCityTable", "GetData", str(MAP))):
        r = invoke(NS, cls, mth, args, wait=4.0)
        txt = r.get("out_txt", "") or json.dumps(r, ensure_ascii=False)[:300]
        REC.setdefault("generic_probe", {})["%s.%s" % (cls, mth)] = txt[:300]
        log("generic probe", cls=cls, method=mth, txt=txt[:160])

    ok_area = bool(REC.get("world_area", {}).get("areas"))
    ok_bor = any(v.get("ids") for v in bor.values())
    REC["verdict"] = "ok" if (ok_area and ok_bor) else ("partial" if (ok_area or ok_bor) else "empty")
    json.dump(REC, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("verdict=%s out=%s" % (REC["verdict"], OUT))
    print("汇总: world_type=%s home_id=%s areas=%s borthpos=%s" % (
        REC.get("world_type", {}).get("ret"), REC.get("home_id", {}).get("value"),
        (REC.get("world_area", {}).get("areas") or [])[:8],
        {k: (v.get("ids") or [])[:4] for k, v in bor.items()}))
    sys.exit(0 if REC["verdict"] == "ok" else 1)


if __name__ == "__main__":
    main()
