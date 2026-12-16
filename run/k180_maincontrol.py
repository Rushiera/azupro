# -*- coding: utf-8 -*-
"""k180_maincontrol（todo #121）：场景内主控实体判据 + 可操作性对照读数。

判据（按强度，写进 F 记录时逐条标）：
  ① 强：`MyPlayerData.get_mainControlEntityId()` 返回非 0（RVA 0x45A4CD0）
  ② 强：`formationHeroes` 非空（Dictionary 指针非 0）且 `m_FormationMainControlIndex` 合理
  ③ 中：`baseInfoData.id == 账号 player_id`（证明拿到的是**本账号**那个实例，不是野指针）
  ④ 可操作：注入输入后 `mainControlPosition` 变化 / 11073 出现带 pos 的上报（由外层对照）

取法（零盲扫 —— 全部指针都由真实对象字段派生，不做 scanmem，避免 AV /
判例 2026-12-04_scanmem-*）：
  AzurWorld(静态 <playerMgr>k__BackingField)          → PlayerManager*
    → m_PlayerDataCenter                             → PlayerDataCenter*
      → myPlayerData                                 → MyPlayerData*
        → m_MainControlEntityId / <mainControlType>k__BackingField /
          formationHeroes / m_FormationMainControlIndex / baseInfoData

用法：
  py-run workspace:azupro/raw/azupro/run/k180_maincontrol.py                # 一次读数（写 k180_mc.json）
  py-run workspace:azupro/raw/azupro/run/k180_maincontrol.py --tag before   # 打标签（对照轮前后各一次）
  py-run workspace:azupro/raw/azupro/run/k180_maincontrol.py --wait 180     # 等 agent 起来（默认 0=不等）
"""
import json
import os
import re
import struct
import sys
import time
import urllib.request

AGENT = "http://127.0.0.1:18781/cmd"
RUN = os.path.dirname(os.path.abspath(__file__))
NS_WORLD = "Lens.Gameplay.Modules.Azur"
NS_PLAYER = "Azur.Gameplay.PlayerModule"
T0 = time.time()

TAG = time.strftime("%H%M%S")
WAIT = 0
argv = sys.argv[1:]
i = 0
while i < len(argv):
    if argv[i] == "--tag" and i + 1 < len(argv):
        TAG = argv[i + 1]; i += 2
    elif argv[i] == "--wait" and i + 1 < len(argv):
        WAIT = int(argv[i + 1]); i += 2
    else:
        i += 1

OUT = os.path.join(RUN, "k180_mc_%s.json" % TAG)
REC = {"tag": TAG, "t0": time.strftime("%Y-%m-%d %H:%M:%S"), "steps": [], "get": {}}
RECF = open(OUT, "w", encoding="utf-8")


def log(msg, **kw):
    o = {"t": round(time.time() - T0, 2), "msg": msg}
    o.update(kw)
    REC["steps"].append(o)
    print("[%6.2fs] %s %s" % (time.time() - T0, msg, json.dumps(kw, ensure_ascii=False)[:500]), flush=True)


def post(obj, timeout=25.0):
    data = json.dumps(obj).encode("utf-8")
    req = urllib.request.Request(AGENT, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read().decode("utf-8", "replace")
    try:
        return json.loads(body)
    except Exception:
        return {"ok": False, "raw": body[:400]}


def val(r):
    """把 getfield 回执压成 (ok, value/err)。"""
    if r.get("ok"):
        return True, r.get("value")
    return False, r.get("error")


def gf(cls_ns, cls, field, obj=0, key=None):
    body = {"cmd": "getfield", "ns": cls_ns, "name": cls, "field": field}
    if obj:
        body["obj"] = hex(obj) if isinstance(obj, int) else obj
    r = post(body)
    ok, v = val(r)
    k = key or ("%s.%s" % (cls, field))
    REC["get"][k] = {"ok": ok, "value": v, "type": r.get("type")}
    log("getfield", field=k, ok=ok, value=v, type=r.get("type"))
    return v if ok else None


def as_ptr(v):
    if v is None:
        return 0
    if isinstance(v, int):
        return v
    s = str(v)
    m = re.match(r"^0x[0-9a-fA-F]+$", s)
    return int(s, 16) if m else 0


def as_int(v):
    if v is None:
        return None
    s = str(v)
    try:
        return int(s, 0)
    except ValueError:
        m = re.match(r"^-?\d+$", s)
        return int(s) if m else None


def parse_inv(r):
    """agent 的 invout 成功回执是纯文本 `OK method=… argc=… ret_type=… ret=… exc=… hdr=…`。
    不解析它 = 把「真值 90003」读成 null（本轮踩过一次，记进记录）。"""
    raw = str(r.get("raw") or "")
    if raw.startswith("OK "):
        kv = dict(re.findall(r"(\w+)=(\S+)", raw))
        out = dict(r)
        out["parsed"] = kv
        out["ok"] = True
        out["method"] = kv.get("method")
        out["argc"] = kv.get("argc")
        out["ret_type"] = kv.get("ret_type")
        out["ret"] = kv.get("ret")
        out["exc"] = kv.get("exc")
        out["hdr"] = kv.get("hdr")
        return out
    return r


def invocation(ns, name, method, obj=0, args="", wait_s=20.0):
    """invoke + invout。🔴 invout 是**异步槽**：读到的是「上一次」的结果。
    判据 = 回执里的 `method=` 必须等于本次方法名（本轮实测：不比对会整体错位一格，
    get_mainControlEntityId 的 90003 被读进 GetIsIdle 那一格）。"""
    try:
        post({"cmd": "invout"}, timeout=8.0)
    except Exception:
        pass
    body = {"cmd": "invoke", "ns": ns, "name": name, "method": method, "args": args}
    if obj:
        body["obj"] = hex(obj) if isinstance(obj, int) else obj
    post(body, timeout=20.0)
    t0 = time.time()
    last = None
    while time.time() - t0 < wait_s:
        try:
            r = post({"cmd": "invout"}, timeout=8.0)
        except Exception:
            time.sleep(0.2)
            continue
        last = r
        p = parse_inv(r)
        if p.get("method") == method:
            return p
        st = str(r.get("state", ""))
        if st not in ("running", "idle", ""):
            return r
        time.sleep(0.2)
    return last or {"ok": False, "error": "timeout"}


def peek_floats(addr, n_floats=3):
    """只 peek 托管对象（boxed）里的值；addr 必须 8 对齐。
    布局实测（2026-12-05）：ret 指针 +0 = 对象/缓存头，+16 起是 Vector3 的 3 个 float。
    🔴 早期版本把原始 4 字节当有符号 int 再除 1.0 —— 打印的是位模式（1051595899），不是坐标。"""
    addr = int(addr)
    if addr <= 0 or addr % 8 != 0:
        return None
    r = post({"cmd": "peek", "addr": hex(addr), "len": str(16 + 4 * n_floats)})
    hx = r.get("hex") or ""
    if not hx:
        return None
    b = bytes.fromhex(hx)
    out = []
    for k in range(n_floats):
        off = 16 + 4 * k
        if len(b) < off + 4:
            return None
        out.append(round(struct.unpack("<f", b[off:off + 4])[0], 4))
    return out


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    if WAIT:
        t0 = time.time()
        while time.time() - t0 < WAIT:
            try:
                r = post({"cmd": "statics", "ns": NS_WORLD, "name": "AzurWorld"}, timeout=4.0)
                if r.get("ok") is not None:
                    log("agent alive", probe=r.get("ok"))
                    break
            except Exception:
                pass
            time.sleep(2.0)

    # 0 活性：statics 一条（若 il2cpp 未就绪会回 error）
    st = post({"cmd": "statics", "ns": NS_WORLD, "name": "AzurWorld"}, timeout=20.0)
    REC["get"]["AzurWorld.statics"] = st
    log("statics AzurWorld", ok=st.get("ok"), items=len(st.get("fields") or st.get("statics") or []) if isinstance(st, dict) else None)

    # 1 AzurWorld 静态 playerMgr → PlayerManager*
    pm = as_ptr(gf(NS_WORLD, "AzurWorld", "<playerMgr>k__BackingField"))
    REC["playerMgr"] = hex(pm) if pm else None
    if not pm:
        log("STOP", why="playerMgr null（未进世界 / 世界未创建）")
        return 0

    # 2 PlayerManager.m_PlayerDataCenter → PlayerDataCenter*
    pdc = as_ptr(gf(NS_PLAYER, "PlayerManager", "m_PlayerDataCenter", obj=pm))
    if not pdc:
        # 兜底：走属性 get_playerDataCenter
        r = invocation(NS_PLAYER, "PlayerManager", "get_playerDataCenter", obj=pm)
        REC["get"]["PlayerManager.get_playerDataCenter"] = r
        pdc = as_ptr(r.get("ret"))
        log("fallback get_playerDataCenter", ret=r.get("ret"), exc=r.get("exc"))
    if not pdc:
        log("STOP", why="PlayerDataCenter null")
        return 0

    # 3 PlayerDataCenter.myPlayerData → MyPlayerData*
    mpd = as_ptr(gf(NS_PLAYER, "PlayerDataCenter", "myPlayerData", obj=pdc))
    if not mpd:
        r = invocation(NS_PLAYER, "PlayerManager", "get_myPlayerData", obj=pm)
        REC["get"]["PlayerManager.get_myPlayerData"] = r
        mpd = as_ptr(r.get("ret"))
        log("fallback get_myPlayerData", ret=r.get("ret"), exc=r.get("exc"))
    if not mpd:
        log("STOP", why="MyPlayerData null")
        return 0
    REC["myPlayerData"] = hex(mpd)
    log("MyPlayerData", ptr=hex(mpd))

    # 4 身份校验：baseInfoData.id == 账号 player_id
    binfo = as_ptr(gf(NS_PLAYER, "MyPlayerData", "baseInfoData", obj=mpd))
    pid = None
    pname = None
    if binfo:
        pid = as_int(gf(NS_PLAYER, "PlayerInfoData", "id", obj=binfo))
        pname = gf(NS_PLAYER, "PlayerInfoData", "playerName", obj=binfo)
    REC["identity"] = {"baseInfoData": hex(binfo) if binfo else None, "player_id": pid, "name": pname}
    log("identity", player_id=pid, name=pname)

    # 5 主控字段（判据 ① ②）
    mcid_field = as_int(gf(NS_PLAYER, "MyPlayerData", "m_MainControlEntityId", obj=mpd))
    # 枚举字段在 read_value 里按 8 字节读（会把下一个字段带进来）——取低 32 位才是真值
    mctype = as_int(gf(NS_PLAYER, "MyPlayerData", "<mainControlType>k__BackingField", obj=mpd))
    if mctype is not None:
        mctype &= 0xFFFFFFFF
    fheroes = as_ptr(gf(NS_PLAYER, "MyPlayerData", "formationHeroes", obj=mpd))
    fmi = as_int(gf(NS_PLAYER, "MyPlayerData", "m_FormationMainControlIndex", obj=mpd))
    revive = as_int(gf(NS_PLAYER, "MyPlayerData", "m_ReviveStatus", obj=mpd))
    if revive is not None:
        revive &= 0xFFFFFFFF
    REC["fields"] = {"m_MainControlEntityId": mcid_field, "mainControlType": mctype,
                     "formationHeroes": hex(fheroes) if fheroes else None,
                     "formationMainControlIndex": fmi, "reviveStatus": revive}

    # 6 判据 ①：invoke getter（RVA 0x45A4CD0）
    r = invocation(NS_PLAYER, "MyPlayerData", "get_mainControlEntityId", obj=mpd)
    REC["invoke_get_mainControlEntityId"] = r
    inv_val = as_int(r.get("ret"))
    log("invoke get_mainControlEntityId", ret=r.get("ret"), exc=r.get("exc"), ret_type=r.get("ret_type"))

    # 7 附加状态（bool 判据走 v16_qb1 读 +16；这里失败不影响主判据）
    mpu = as_ptr(gf(NS_PLAYER, "PlayerManager", "<myPlayerUnit>k__BackingField", obj=pm))
    cbox = as_ptr(gf(NS_PLAYER, "PlayerManager", "m_ControllerBox", obj=pm))
    REC["unit"] = {"myPlayerUnit": hex(mpu) if mpu else None,
                   "m_ControllerBox": hex(cbox) if cbox else None}
    log("unit", myPlayerUnit=REC["unit"]["myPlayerUnit"], controllerBox=REC["unit"]["m_ControllerBox"])

    for m in ("GetIsIdle", "GetIsSwimming", "GetIsReviveStatus"):
        rr = invocation(NS_PLAYER, "MyPlayerData", m, obj=mpd, wait_s=12.0)
        REC["invoke_" + m] = rr
        log("invoke " + m, ret=rr.get("ret"), exc=rr.get("exc"))

    # 8 位置（可操作性前后对照用）
    r = invocation(NS_PLAYER, "MyPlayerData", "get_mainControlPosition", obj=mpd, wait_s=12.0)
    REC["invoke_get_mainControlPosition"] = r
    pret = as_ptr(r.get("ret"))
    pos = None
    raw_hex = None
    if pret:
        pr = post({"cmd": "peek", "addr": hex(pret), "len": "32"})
        raw_hex = pr.get("hex")
        REC["pos_raw"] = {"ret": hex(pret), "hex": raw_hex}
        pos = peek_floats(pret)
    REC["pos"] = pos
    log("pos(mainControlPosition)", ret=r.get("ret"), xyz=pos, raw=raw_hex)

    # 9 汇总判定
    verdict = {
        "identity_ok": (pid == 10001) if pid is not None else None,
        "field_nonzero": bool(mcid_field and mcid_field != 0),
        "invoke_nonzero": bool(inv_val and inv_val != 0),
        "consistent": (mcid_field == inv_val) if (mcid_field is not None and inv_val is not None) else None,
        "formationHeroes_nonnull": bool(fheroes),
        "mainControlType": mctype,
        "entity_id": inv_val if inv_val is not None else mcid_field,
        "pos": pos,
    }
    REC["verdict"] = verdict
    print("\n===== VERDICT =====")
    print(json.dumps(verdict, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    try:
        rc = main()
    finally:
        json.dump(REC, RECF, ensure_ascii=False, indent=1)
        RECF.close()
        print("out=%s" % OUT)
    sys.exit(rc if isinstance(rc, int) else 0)
