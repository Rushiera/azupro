# -*- coding: utf-8 -*-
"""k150：一次上机取表值 + 场景数据面（todo #102 前半 / #107 / #110）。

设计原则：**先静态 Get\*（子类自己的 public static）**，再决定是否解 MMap 容器。
每一节都独立 try/except —— 一项失败不中断其余项；结果落 run/k150_result.json。

分节
  S1 静态面快照：statics 若干类（看哪些字段可读）
  S2 表值（子类静态方法，全部 public static，agent 的 invoke 可达）
     ① TDWorldCityTable.GetWorldType(700)          —— 对照（已知 3）
     ② TDGameTable.GetData("HOME_ID") + TDGame.get_value/get_title
     ③ TDWorldAreaTable.GetAllArea(<homeId>) / GetCurSceneAreaListFirstId
     ④ TDWorldBorthposTable.GetAllIdsByMapId(700, pointType)
     ⑤ TableMgr.GetTableOffset("scene_mode"/"world_city") —— 表是否在 MMap 索引里
  S3 sceneMode 面（缺静态入口，逐条记录「找不到」这一事实）
     ⑥ TDSceneModeTable.GetData(1) / GetInstance()（预期 method_not_found —— 泛型基类）
     ⑦ TableMgr.m_TableCacheDict → Dictionary.get_Item("scene_mode") → 表实例
     ⑧ AzurWorld.get_Instance() → get_OnlineMode / get_IsMulitPlayerOnlineMode
  S4 场景数据面（#107）
     ⑨ AzurAssets.CheckLocationValid(<sceneLevels 路径>) / GetLocationPackage
     ⑩ BrgDataMgr.Get() → getfield sceneLevels / _sceneLevelsHandle

用法：py-run workspace:azupro/raw/azupro/run/k150_tables.py   （游戏已起、18781 就绪）
判据：每节打印 ok/err；整体结果 JSON 落盘。
"""
import json
import os
import re
import sys
import time
import urllib.request

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

AGENT = "http://127.0.0.1:18781/cmd"
RUN = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(RUN, "k150_result.json")
PEEK_MAX = 128

SCENELEVELS = ("Scene/Standalone/StreamingScene/unity_home_pv_art/Visible/Brg/Data/sceneLevels.asset")

RESULT = {"sections": {}}


def log(section, key, value):
    RESULT["sections"].setdefault(section, {})[key] = value
    print("[%s] %s = %s" % (section, key, value))


def cmd_raw(**kw):
    req = urllib.request.Request(AGENT, data=json.dumps(kw).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.read().decode("utf-8", "replace")


def cmd(**kw):
    txt = cmd_raw(**kw)
    try:
        return json.loads(txt)
    except Exception:
        return {"ok": False, "raw": txt}


def peek(addr, n):
    n = min(int(n), PEEK_MAX)
    if addr % 8 != 0:
        raise RuntimeError("unaligned peek 0x%x" % addr)
    r = cmd(cmd="peek", addr=hex(addr), len=str(n))
    hx = r.get("hex")
    if not hx:
        m = re.search(r'"hex":"([0-9a-fA-F]*)"', str(r.get("raw", "")))
        hx = m.group(1) if m else ""
    if not hx:
        raise RuntimeError("peek fail 0x%x: %s" % (addr, str(r)[:120]))
    return bytes.fromhex(hx)


def u32(b, off):
    return int.from_bytes(b[off:off + 4], "little")


def u64(b, off):
    return int.from_bytes(b[off:off + 8], "little")


def i32(b, off):
    return int.from_bytes(b[off:off + 4], "little", signed=True)


def plausible(p):
    return 0x10000 <= p < 0x7FFFFFFFFFFF


def read_il2cpp_string(p):
    """Il2CppString：+0x10 length(int32)、+0x14 起 UTF-16LE。"""
    if not plausible(p):
        return ""
    b = peek(p, 0x18 + 2 * 80)
    ln = i32(b, 0x10)
    if ln < 0 or ln > 200:
        raise RuntimeError("string len 不合理 %d" % ln)
    raw = b[0x14:0x14 + 2 * ln]
    return raw.decode("utf-16-le", "replace")


def statics_map(ns, name):
    """statics 回执：字段清单可能在 'statics' 或 'raw' 字符串里。"""
    r = cmd(cmd="statics", ns=ns, name=name)
    d = r.get("statics")
    if isinstance(d, dict) and d:
        return d, r
    raw = str(r.get("raw", ""))
    out = {}
    for m in re.finditer(r'"([A-Za-z_<>0-9.]+)\\?":\s*\\?"?(0x[0-9a-fA-F]+|null)\\?"?', raw):
        out[m.group(1)] = m.group(2)
    return out, r


def invoke_wait(ns, name, method, obj=0, args="", tries=3):
    """invoke 是共享单槽（异步），并行会话会串位 —— 每次结果必须用 method 名校验。"""
    for _ in range(tries):
        # 先看槽：idle/running 是干净起点；OK/ERR 是残留（丢弃，下一次 invoke 会覆盖）
        try:
            cmd_raw(cmd="invout")
        except Exception:
            pass
        cmd(cmd="invoke", ns=ns, name=name, method=method,
            obj=(hex(obj) if obj else ""), args=args)
        for _ in range(500):
            t = cmd_raw(cmd="invout")
            if t.startswith("OK ") or t.startswith("ERR"):
                if t.startswith("OK ") and ("method=%s " % method) not in t:
                    continue  # 别人的结果：继续等自己的
                return t
            time.sleep(0.02)
    return "TIMEOUT"


def ret_token(txt, key):
    for tok in txt.split():
        if tok.startswith(key + "="):
            return tok[len(key) + 1:]
    return ""


def ret_addr(txt):
    t = ret_token(txt, "ret")
    try:
        return int(t, 16)
    except Exception:
        return 0


def read_list_int(p):
    """List<int>：+0x10 _items、+0x18 _size；数组元素区 +0x20。"""
    if not plausible(p):
        return None
    h = peek(p, 0x20)
    items = u64(h, 0x10)
    size = i32(h, 0x18)
    if not plausible(items) or size < 0 or size > 200:
        return {"size": size, "items": hex(items) if items else "0", "values": []}
    ah = peek(items, 0x20)
    n = i32(ah, 0x18)
    vals = []
    for k in range(min(size, 64)):
        vals.append(i32(peek(items + 0x20 + 4 * k, 4), 0))
    return {"size": size, "arr_len": n, "values": vals}


# ---------------------------------------------------------------- S1 statics
def s1_statics():
    for ns, name in [
        ("Azur.Gameplay.Table", "TDSceneModeTable"),
        ("Azur.Gameplay.Table", "TDWorldCityTable"),
        ("Azur.Gameplay.Table", "TDWorldAreaTable"),
        ("Azur.Gameplay.Table", "TDWorldBorthposTable"),
        ("Azur.Gameplay.Table", "TDGameTable"),
        ("Azur.Gameplay.Core.Table", "TableMgr"),
        ("AzurEngine.Streaming.BRG.FillAll", "BrgDataMgr"),
    ]:
        try:
            d, r = statics_map(ns, name)
            log("S1", "%s.%s" % (ns, name), {"fields": d, "ok": r.get("ok")})
        except Exception as e:
            log("S1", "%s.%s" % (ns, name), {"err": str(e)[:160]})


# ---------------------------------------------------- S2 子类静态方法取表值
def s2_tables():
    # ① 对照：WorldCity.GetWorldType(700)（已知 = 3 = Home）
    try:
        line = invoke_wait("Azur.Gameplay.Table", "TDWorldCityTable", "GetWorldType", 0, "700")
        p = ret_addr(line)
        val = None
        if p:
            val = i32(peek(p, 0x18), 0x10)
        log("S2", "GetWorldType(700)", {"line": line[:200], "ret": hex(p) if p else "0",
                                        "value_at_0x10": val})
    except Exception as e:
        log("S2", "GetWorldType(700)", {"err": str(e)[:160]})

    # ② game 表 HOME_ID 行
    home_id = None
    try:
        line = invoke_wait("Azur.Gameplay.Table", "TDGameTable", "GetData", 0, "str:HOME_ID")
        p = ret_addr(line)
        info = {"line": line[:200], "ret": hex(p) if p else "0"}
        if p:
            b = peek(p, 0x30)
            info["struct_rowOffset"] = i32(b, 0x10)
            # struct 实例方法：先试 boxed 指针，再试 +0x10
            for cand_obj, tag in ((p, "obj=boxed"), (p + 0x10, "obj=boxed+0x10")):
                t = invoke_wait("Azur.Gameplay.Table", "TDGame", "get_value", cand_obj, "")
                info[tag] = t[:160]
                q = ret_addr(t)
                if q:
                    try:
                        info[tag + "_str"] = read_il2cpp_string(q)
                        break
                    except Exception as e2:
                        info[tag + "_str_err"] = str(e2)[:80]
            home_id = info.get("obj=boxed_str") or info.get("obj=boxed+0x10_str")
            try:
                home_id = int(str(home_id).strip()) if home_id is not None else None
            except Exception:
                pass
            info["home_id_parsed"] = home_id
        log("S2", "GameTable.GetData(HOME_ID)", info)
    except Exception as e:
        log("S2", "GameTable.GetData(HOME_ID)", {"err": str(e)[:160]})

    # ③ world_area：HOME_ID 的 area 列表 + 首 id
    scene_id = home_id if isinstance(home_id, int) and home_id > 0 else 700
    for meth, nargs in (("GetAllArea", 1), ("GetCurSceneAreaListFirstId", 1)):
        try:
            line = invoke_wait("Azur.Gameplay.Table", "TDWorldAreaTable", meth, 0, str(scene_id))
            p = ret_addr(line)
            if meth == "GetAllArea":
                info = {"scene_id": scene_id, "line": line[:160], "list": read_list_int(p) if p else None}
            else:
                info = {"scene_id": scene_id, "line": line[:160],
                        "ret_int": i32(peek(p, 0x18), 0x10) if p else None}
            log("S2", "Area.%s(%d)" % (meth, scene_id), info)
        except Exception as e:
            log("S2", "Area.%s(%d)" % (meth, scene_id), {"err": str(e)[:160]})

    # ④ world_borthpos：按 mapId 取全部 id（pointType 1/2 各一次）
    for pt in (1, 2):
        try:
            line = invoke_wait("Azur.Gameplay.Table", "TDWorldBorthposTable",
                               "GetAllIdsByMapId", 0, "700|%d" % pt)
            p = ret_addr(line)
            log("S2", "Borthpos.GetAllIdsByMapId(700,%d)" % pt,
                {"line": line[:160], "list": read_list_int(p) if p else None})
        except Exception as e:
            log("S2", "Borthpos.GetAllIdsByMapId(700,%d)" % pt, {"err": str(e)[:160]})

    # ⑤ MMap 索引里有没有这张表（GetTableOffset）
    for tname in ("scene_mode", "world_city", "game", "sceneMode", "SceneMode"):
        try:
            line = invoke_wait("Azur.Gameplay.Core.Table", "TableMgr", "GetTableOffset",
                               0, "str:%s|str:" % tname)
            p = ret_addr(line)
            log("S2", "GetTableOffset(%s)" % tname,
                {"line": line[:160], "ret_int": i32(peek(p, 0x18), 0x10) if p else None})
        except Exception as e:
            log("S2", "GetTableOffset(%s)" % tname, {"err": str(e)[:160]})


# ---------------------------------------------------------- S3 sceneMode 面
def s3_scenemode():
    # ⑥ TDSceneModeTable：先列本类方法（预期只有 6 个自身方法）
    try:
        r = cmd(cmd="methods", ns="Azur.Gameplay.Table", name="TDSceneModeTable")
        log("S3", "methods(TDSceneModeTable)", str(r)[:600])
    except Exception as e:
        log("S3", "methods(TDSceneModeTable)", {"err": str(e)[:160]})
    for meth, argc in (("GetData", "1"), ("GetInstance", ""), ("Dump", "")):
        try:
            line = invoke_wait("Azur.Gameplay.Table", "TDSceneModeTable", meth, 0, argc)
            log("S3", "TDSceneModeTable.%s" % meth, {"line": line[:200]})
        except Exception as e:
            log("S3", "TDSceneModeTable.%s" % meth, {"err": str(e)[:160]})

    # ⑦ TableMgr.m_TableCacheDict → Dictionary.get_Item("scene_mode")
    try:
        d, _ = statics_map("Azur.Gameplay.Core.Table", "TableMgr")
        log("S3", "TableMgr.statics", d)
        dict_p = None
        for k, v in d.items():
            if "TableCacheDict" in k and isinstance(v, str) and v.startswith("0x"):
                dict_p = int(v, 16)
                break
        if dict_p:
            for tname in ("scene_mode", "SceneMode", "sceneMode"):
                line = invoke_wait("System.Collections.Generic", "Dictionary`2", "get_Item",
                                   dict_p, "str:%s" % tname)
                log("S3", "cacheDict.get_Item(%s)" % tname, {"line": line[:200],
                                                             "ret": hex(ret_addr(line))})
                p = ret_addr(line)
                if p:
                    # 表实例：试 getfield m_RowCount（若在基类会 field_not_found）
                    for fld in ("m_RowCount", "m_DataRowWidth"):
                        g = cmd(cmd="getfield", ns="Azur.Gameplay.Table",
                                name="TDSceneModeTable", field=fld, obj=hex(p))
                        log("S3", "table.getfield(%s)" % fld, str(g)[:200])
                    break
        else:
            log("S3", "cacheDict", {"err": "m_TableCacheDict 指针未取到"})
    except Exception as e:
        log("S3", "cacheDict", {"err": str(e)[:160]})

    # ⑧ AzurWorld.OnlineMode / IsMulitPlayerOnlineMode
    try:
        line = invoke_wait("Lens.Gameplay.Modules.Azur", "AzurWorld", "get_Instance", 0, "")
        p = ret_addr(line)
        log("S3", "AzurWorld.get_Instance", {"line": line[:160], "ret": hex(p) if p else "0"})
        if not p:
            # ns 可能不同：退回 search 形态
            line = invoke_wait("Azur.Gameplay", "AzurWorld", "get_Instance", 0, "")
            p = ret_addr(line)
            log("S3", "AzurWorld.get_Instance(alt ns)", {"line": line[:160], "ret": hex(p) if p else "0"})
        if p:
            for meth in ("get_OnlineMode", "get_IsMulitPlayerOnlineMode", "get_CurWorldId"):
                t = invoke_wait("Lens.Gameplay.Modules.Azur", "AzurWorld", meth, p, "")
                if t.startswith("ERR"):
                    t = invoke_wait("Azur.Gameplay", "AzurWorld", meth, p, "")
                q = ret_addr(t)
                v = None
                if q:
                    v = i32(peek(q, 0x18), 0x10)
                log("S3", "AzurWorld.%s" % meth, {"line": t[:160], "value": v})
    except Exception as e:
        log("S3", "AzurWorld", {"err": str(e)[:160]})


# ------------------------------------------------------------ S4 场景数据面
def s4_scene():
    try:
        line = invoke_wait("Lens.Framework", "AzurAssets", "CheckLocationValid",
                           0, "str:%s" % SCENELEVELS)
        if line.startswith("ERR"):
            line = invoke_wait("", "AzurAssets", "CheckLocationValid", 0, "str:%s" % SCENELEVELS)
        log("S4", "CheckLocationValid(sceneLevels)", {"line": line[:200]})
    except Exception as e:
        log("S4", "CheckLocationValid", {"err": str(e)[:160]})

    try:
        line = invoke_wait("Lens.Framework", "AzurAssets", "GetLocationPackage",
                           0, "str:%s" % SCENELEVELS)
        p = ret_addr(line)
        info = {"line": line[:200], "ret": hex(p) if p else "0"}
        if p:
            t = invoke_wait("YooAsset", "ResourcePackage", "get_PackageName", p, "")
            q = ret_addr(t)
            info["packageName_line"] = t[:160]
            if q:
                info["packageName"] = read_il2cpp_string(q)
        log("S4", "GetLocationPackage(sceneLevels)", info)
    except Exception as e:
        log("S4", "GetLocationPackage", {"err": str(e)[:160]})

    try:
        line = invoke_wait("AzurEngine.Streaming.BRG.FillAll", "BrgDataMgr", "Get", 0, "")
        if line.startswith("ERR"):
            line = invoke_wait("AzurEngine.Streaming.BRG", "BrgDataMgr", "Get", 0, "")
        p = ret_addr(line)
        log("S4", "BrgDataMgr.Get", {"line": line[:160], "ret": hex(p) if p else "0"})
        if p:
            for fld in ("sceneLevels", "_sceneLevelsHandle"):
                g = cmd(cmd="getfield", ns="AzurEngine.Streaming.BRG.FillAll",
                        name="BrgDataMgr", field=fld, obj=hex(p))
                log("S4", "BrgDataMgr.%s" % fld, str(g)[:240])
    except Exception as e:
        log("S4", "BrgDataMgr", {"err": str(e)[:160]})


def main():
    if cmd(cmd="ping").get("ok") is False:
        print("agent 未就绪")
        return 2
    for fn in (s1_statics, s2_tables, s3_scenemode, s4_scene):
        try:
            fn()
        except Exception as e:
            log(fn.__name__, "FATAL", str(e)[:200])
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(RESULT, f, ensure_ascii=False, indent=1)
    print("saved", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
