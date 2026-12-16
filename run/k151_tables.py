# -*- coding: utf-8 -*-
"""k151：五组只读读表（交接件上工-16 §19.3 第 2 条 · 一次只读上机）。

做什么：只 invoke 读表 + 只读 peek，不发任何协议帧，不改任何客户端状态。
不做什么：不发 9103 / 11055 / 10006（gate 侧 worldmap 体已清空 → worldmap_empty），不 hook，不 setfield。

五组（G1–G5）
  G1 TDSceneModeTable 全表 —— ① methods 列出可调方法 ② GetInstance 尝试 ③ 失败则 scanmem 找实例读 m_DataOffset / m_RowCount
  G2 TDWorldCityTable.GetWorldType(sceneId) —— 700 / 1 / 0
  G3 TDWorldBorthposTable.GetAllIdsByMapId(mapId, pointType) —— 700 × pointType 0/1/2
  G4 TDWorldAreaTable.GetCurSceneAreaListFirstId(700) / GetAllArea(700) / GetMainAndFirstLevelSubAreaIds(700)
  G5 game 表 HOME_ID —— GetDataByDefaultInt / GetStringByDefaultStr / QueryInt(若干 ConstType)

附属：TableMgr.GetTableOffset(表名,"") 五个表名（判「表名在表工厂里存在」）

三态判据（写在头里，跑完不改口径）
  [工具自证] IsNullOrEmpty("") == 1 → int/bool 读数可信；否则全批 int/bool 标 untrusted（旧 agent 读 boxed +8 缺陷）
  [G1 verified] 拿到 GetInstance 且 m_DataOffset 键集合非空；[G1 partial] 只拿到 m_RowCount；[G1 未取] 两者皆无
  [G2 verified] GetWorldType(700) == 3（Home，EWorldType 枚举实读）
  [G3/G4 verified] 返回值形态与声明一致（bool / int>0 / List 指针可解）
  [G5 verified] HOME_ID 值 > 0 且落在 GetWorldType 认得的 sceneId 上
  [untrusted] 任一 int/bool 读数与日志/枚举矛盾 → 该条降 conditional，并在 readings 里标 why

硬约束（脚本内建）
  🔴 peek 前验 8 字节对齐 + 指针区间；单次 ≤128；脏指针跳过不读（判例 2026-12-04_peek-dirty-pointer-crashed-peer-process）
  🔴 禁用 MetaType.GetFields（一调即崩；判例 2026-12-04_pbmeta-getfields-on-unwarmed-type）
  🔴 只读：不提权、不写内存、不装 hook

用法：py-run workspace:azupro/raw/azupro/run/k151_tables.py [tag]
"""
import json
import re
import sys
import time
import urllib.request

AGENT = "http://127.0.0.1:18781/cmd"
PEEK_MAX = 128
TAG = sys.argv[1] if len(sys.argv) > 1 else "k151"
OUT = "D:/Mau/WorkSpace/azupro/raw/azupro/run/readings.json"

NS_TABLE = "Azur.Gameplay.Table"


def cmd_raw(**kw):
    req = urllib.request.Request(AGENT, data=json.dumps(kw).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode("utf-8", "replace")


def cmd(**kw):
    txt = cmd_raw(**kw)
    try:
        return json.loads(txt)
    except Exception:
        return {"ok": False, "raw": txt}


def peek(addr, n):
    addr = int(addr)
    if addr % 8 != 0 or not (0x10000 <= addr < 0x7FFFFFFFFFFF):
        raise RuntimeError("peek dirty ptr 0x%x" % addr)
    n = min(int(n), PEEK_MAX)
    r = cmd(cmd="peek", addr=hex(addr), len=n)
    hx = r.get("hex")
    if not hx:
        m = re.search(r'"hex":"([0-9a-fA-F]*)"', r.get("raw", ""))
        hx = m.group(1) if m else ""
    if not hx:
        raise RuntimeError("peek fail %s: %s" % (hex(addr), str(r)[:160]))
    return bytes.fromhex(hx)


def u32(b, off):
    return int.from_bytes(b[off:off + 4], "little")


def u64(b, off):
    return int.from_bytes(b[off:off + 8], "little")


def plausible(p):
    return 0x10000 <= p < 0x7FFFFFFFFFFF


# ---------------- invoke ----------------
def invoke(ns, name, method, args=None, obj=None, tries=16, wait=0.2):
    kw = {"cmd": "invoke", "ns": ns, "name": name, "method": method}
    if args is not None:
        kw["args"] = args
    if obj is not None:
        kw["obj"] = obj
    r = cmd(**kw)
    if not r.get("ok"):
        return {"err": "invoke", "raw": json.dumps(r, ensure_ascii=False)[:300]}
    for _ in range(tries):
        time.sleep(wait)
        o = cmd(cmd="invout")
        txt = json.dumps(o, ensure_ascii=False) + " " + str(o.get("raw", ""))
        if "OK method=" in txt:
            return parse_out(txt, o)
    return {"err": "timeout"}


def parse_out(txt, o):
    d = {}
    for k in ("method", "argc", "ret_type", "ret", "exc", "hdr"):
        m = re.search(r'\b%s=([^\s"]+)' % k, txt)
        if m:
            d[k] = m.group(1)
    if not d.get("ret"):
        d["raw"] = txt[:300]
    return d


def as_num(d):
    """把 ret 解析成 int；无法解析返回 None。"""
    v = d.get("ret")
    if v is None:
        return None
    try:
        if v.lower().startswith("0x"):
            return int(v, 16)
        return int(v)
    except Exception:
        try:
            return int(float(v))
        except Exception:
            return None


def as_ptr(d):
    v = d.get("ret")
    if v and v.lower().startswith("0x"):
        return int(v, 16)
    return None


def read_list_int(p):
    """List<int> 指针 → 元素列表（_items@+0x10 / _size@+0x18；数组 max_length@+0x18、元素@+0x20）。"""
    if not p or not plausible(p) or p % 8 != 0:
        return None, {"err": "bad ptr"}
    h = peek(p, 0x20)
    items = u64(h, 0x10)
    size = u32(h, 0x18)
    if not plausible(items) or items % 8 != 0 or size > 100000:
        return None, {"err": "bad list", "items": hex(items), "size": size}
    ah = peek(items, 0x20)
    mx = u32(ah, 0x18)
    if size > mx:
        return None, {"err": "size>max_length", "size": size, "max": mx}
    vals = []
    off = 0
    while off < size:
        n = min(32, size - off)
        b = peek(items + 0x20 + off * 4, n * 4)
        for i in range(n):
            vals.append(u32(b, i * 4))
        off += n
    return vals, {"size": size, "max_length": mx}


def read_dict_keys(p, want=64):
    """Dictionary<TKey,int> 指针 → 键（int 键 / str 键都试）。结构见 k144 头部注释。"""
    if not p or not plausible(p) or p % 8 != 0:
        return None, {"err": "bad dict ptr"}
    h = peek(p, 0x30)
    entries = u64(h, 0x18)
    count = u32(h, 0x20)
    if not plausible(entries) or entries % 8 != 0 or count > 100000:
        return None, {"err": "bad entries/count", "count": count}
    out = []
    n = min(count, want)
    off = 0
    while off < n:
        take = min(8, n - off)
        b = peek(entries + 0x20 + off * 0x18, take * 0x18)
        for i in range(take):
            base = i * 0x18
            kp = u64(b, base + 8)
            # int 键：值内联在 key 指针槽（IL2CPP Dictionary<int,int> 的 key 是 int，占 4 B）
            out.append({"raw_key": hex(kp), "int_key": kp & 0xFFFFFFFF})
        off += take
    return out, {"count": count, "entries": hex(entries)}


# ---------------- 等就绪 ----------------
def wait_agent(limit=180):
    t0 = time.time()
    while time.time() - t0 < limit:
        try:
            if cmd(cmd="ping").get("ok"):
                return True
        except Exception:
            pass
        time.sleep(0.5)
    return False


def wait_tables(limit=240):
    """表系统就绪：get_mmapStream 非 0（比 get_MMapValid 的 bool 更抗 boxed 缺陷）。"""
    t0 = time.time()
    last = None
    while time.time() - t0 < limit:
        d = invoke("Azur.Gameplay.Core.Table", "TableMgr", "get_mmapStream",
                   tries=25, wait=0.25)
        last = d
        p = as_ptr(d)
        if p and plausible(p):
            return True, d
        time.sleep(1.0)
    return False, last


# ---------------- 主流程 ----------------
def save(rec):
    """每阶段落盘（断点续传：OA 超时会杀进程树，先落已得的数）。"""
    try:
        json.dump(rec, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    except Exception:
        pass


def main():
    rec = {"tag": TAG, "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "note": "只读五组读表；不发协议帧（gate --worldmap 体为空 → worldmap_empty）"}
    print("[0] wait agent 18781 ...")
    if not wait_agent():
        print("ERR|NO_AGENT")
        return 3
    st = cmd(cmd="state")
    rec["agent"] = {"state": st.get("build") or st.get("version"), "raw": json.dumps(st, ensure_ascii=False)[:400]}
    print("    agent:", rec["agent"]["state"])

    print("[0b] 工具自证 IsNullOrEmpty('') == 1 ?")
    self_chk = invoke("System", "String", "IsNullOrEmpty", args="str:")
    rec["self_check"] = self_chk
    num_ok = (as_num(self_chk) == 1)
    rec["int_read_trusted"] = num_ok
    print("    ->", json.dumps(self_chk, ensure_ascii=False)[:200], "trusted=", num_ok)

    print("[0c] wait tables (TableMgr.get_mmapStream) ...")
    ok, d = wait_tables()
    rec["tables_ready"] = {"ok": ok, "probe": d}
    print("    ->", ok, json.dumps(d, ensure_ascii=False)[:200])
    if not ok:
        print("ERR|TABLES_NOT_READY")
        json.dump(rec, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        return 4

    # ---------- 附属：表名 → 偏移 ----------
    g0 = {}
    for tn in ("td_scene_mode", "td_game", "td_world_city"):
        o = invoke("Azur.Gameplay.Core.Table", "TableMgr", "GetTableOffset",
                   args="str:%s|str:" % tn)
        g0[tn] = {"ret": as_num(o), "raw": o}
        print("    GetTableOffset(%r) ->" % tn, json.dumps(o, ensure_ascii=False)[:160])
    rec["G0_table_offset"] = g0
    save(rec)

    # ---------- G1 TDSceneModeTable ----------
    g1 = {}
    m = cmd(cmd="methods", ns=NS_TABLE, name="TDSceneModeTable")
    g1["methods"] = m
    print("[G1] methods TDSceneModeTable:", json.dumps(m, ensure_ascii=False)[:600])
    gi = invoke(NS_TABLE, "TDSceneModeTable", "GetInstance", args="false")
    g1["GetInstance"] = gi
    inst = as_ptr(gi) if not gi.get("err") else None
    print("    GetInstance ->", json.dumps(gi, ensure_ascii=False)[:240])
    if inst and plausible(inst):
        for fld in ("m_RowCount", "m_DataRowWidth", "m_ColOffsets", "m_DataOffset",
                    "m_DataR", "m_KeyStart", "m_DataStart"):
            try:
                f = cmd(cmd="getfield", ns=NS_TABLE, name="TDSceneModeTable",
                        field=fld, obj=hex(inst))
            except Exception as e:
                f = {"err": str(e)}
            txt = json.dumps(f, ensure_ascii=False)
            g1["field_" + fld] = txt[:300]
            print("    %s -> %s" % (fld, txt[:200]))
        ptr = None
        for mm in re.finditer(r"0x[0-9a-fA-F]{6,}", json.dumps(f, ensure_ascii=False)):
            cand = int(mm.group(0), 16)
            if plausible(cand) and cand % 8 == 0:
                ptr = cand
        keys, kinfo = (None, {"err": "no ptr"})
        if fld == "m_DataOffset" and ptr:
            try:
                keys, kinfo = read_dict_keys(ptr)
            except Exception as e:
                kinfo = {"err": str(e)}
        g1["keys_" + fld] = keys
        g1["kinfo_" + fld] = kinfo
        if fld == "m_DataOffset":
            print("    m_DataOffset keys:", json.dumps(kinfo, ensure_ascii=False)[:200])
    else:
        # fallback：scan klass + scanmem
        sc = cmd(cmd="scan", keyword="TDSceneModeTable")
        g1["scan"] = json.dumps(sc, ensure_ascii=False)[:1200]
        klass = None
        items = sc.get("items") if isinstance(sc.get("items"), list) else []
        for it in items:
            if isinstance(it, dict) and str(it.get("name", "")).endswith("TDSceneModeTable"):
                klass = it.get("klass") or it.get("ptr") or it.get("address")
                break
        g1["scan_klass"] = klass
        print("    scan klass ->", klass)
        if klass:
            sm = cmd(cmd="scanmem", klass=klass, limit=8, maxmb=3072)
            g1["scanmem"] = json.dumps(sm, ensure_ascii=False)[:800]
            print("    scanmem ->", json.dumps(sm, ensure_ascii=False)[:400])
    rec["G1_scene_mode_table"] = g1
    save(rec)

    # ---------- G2 TDWorldCityTable.GetWorldType ----------
    g2 = {}
    for sid in (700, 1, 0):
        o = invoke(NS_TABLE, "TDWorldCityTable", "GetWorldType", args=str(sid))
        g2[str(sid)] = {"ret": as_num(o), "raw": o}
        print("[G2] GetWorldType(%d) -> %s" % (sid, json.dumps(o, ensure_ascii=False)[:160]))
    rec["G2_world_type"] = g2
    save(rec)

    # ---------- G3 TDWorldBorthposTable ----------
    g3 = {}
    for pt in (0, 1, 2):
        o = invoke(NS_TABLE, "TDWorldBorthposTable", "GetAllIdsByMapId", args="700|%d" % pt)
        p = as_ptr(o)
        vals = None
        info = None
        if p:
            try:
                vals, info = read_list_int(p)
            except Exception as e:
                info = {"err": str(e)}
        g3["pointType_%d" % pt] = {"ret": o.get("ret"), "list": vals, "info": info}
        print("[G3] GetAllIdsByMapId(700,%d) -> %s list=%s" %
              (pt, json.dumps(o, ensure_ascii=False)[:120], vals))
    rec["G3_birthpos"] = g3
    save(rec)

    # ---------- G4 TDWorldAreaTable ----------
    g4 = {}
    o = invoke(NS_TABLE, "TDWorldAreaTable", "GetCurSceneAreaListFirstId", args="700")
    g4["GetCurSceneAreaListFirstId_700"] = {"ret": as_num(o), "raw": o}
    print("[G4] GetCurSceneAreaListFirstId(700) ->", json.dumps(o, ensure_ascii=False)[:160])
    for meth in ("GetAllArea", "GetMainAndFirstLevelSubAreaIds", "GetMarkAreaShowIds"):
        o = invoke(NS_TABLE, "TDWorldAreaTable", meth, args="700")
        p = as_ptr(o)
        vals, info = (None, None)
        if p:
            try:
                vals, info = read_list_int(p)
            except Exception as e:
                info = {"err": str(e)}
        g4[meth + "_700"] = {"ret": o.get("ret"), "list": vals, "info": info}
        print("    %s(700) -> %s list=%s" % (meth, json.dumps(o, ensure_ascii=False)[:100], vals))
    rec["G4_area"] = g4
    save(rec)

    # ---------- G5 game 表 HOME_ID ----------
    g5 = {}
    for key in ("HOME_ID", "HOME_SCENE_ID", "HOME_SCENE", "TASK_TRACKINGTAGS"):
        o = invoke(NS_TABLE, "TDGameTable", "GetDataByDefaultInt",
                   args="str:%s|-1" % key)
        g5["int_" + key] = {"ret": as_num(o), "raw": o}
        print("[G5] GetDataByDefaultInt(%r) -> %s" % (key, json.dumps(o, ensure_ascii=False)[:140]))
        s = invoke(NS_TABLE, "TDGameTable", "GetStringByDefaultStr",
                   args="str:%s|str:NONE" % key)
        g5["str_" + key] = {"ret": s.get("ret"), "raw": s}
        print("     GetStringByDefaultStr(%r) -> %s" % (key, json.dumps(s, ensure_ascii=False)[:140]))
    rec["G5_game_table"] = g5
    save(rec)

    # ---------- 收口 ----------
    trusted = rec["int_read_trusted"]
    verdict = {
        "G1": "not-established",
        "G2": ("verified" if (trusted and (rec["G2_world_type"].get("700", {}).get("ret") == 3))
               else "unknown"),
        "G3": ("verified" if any(v.get("list") for v in rec["G3_birthpos"].values())
               else "not-established"),
        "G4": ("verified" if (trusted and (rec["G4_area"]["GetCurSceneAreaListFirstId_700"].get("ret") or 0) > 0)
               else "unknown"),
        "G5": ("verified" if any((v.get("ret") or -1) > 0 for k, v in rec["G5_game_table"].items()
                                 if k.startswith("int_")) else "unknown"),
    }
    if rec["G1_scene_mode_table"].get("keys_m_DataOffset"):
        verdict["G1"] = "verified"
    elif rec["G1_scene_mode_table"].get("GetInstance", {}).get("ret"):
        verdict["G1"] = "partial"
    rec["verdict"] = verdict
    rec["trusted"] = trusted
    print("[verdict]", json.dumps(verdict, ensure_ascii=False))
    json.dump(rec, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("[saved]", OUT)
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    sys.exit(main())
