# -*- coding: utf-8 -*-
"""k186_input_readings（todo #129 上机六读数 + 受控注入对照）· v2。

v1 踩到的三处观测面缺陷（本版修复，见 ⑯④ 同型）：
  1. `statics` 回执**不是合法 JSON**（字符串值里引号未转义，如 `"SCHEME_GAMEPAD":""Gamepad""`）
     → json.loads 失败 → 字段数 0。改按文本正则抓 `"key":"value"`（value 取到下一个未转义 "）。
  2. `peek` 单次上限 **256 字节**（agent peek_json 硬限）→ 长字符串（诊断串 330 B）读回 0。
     改 `peek_all` 分段读。
  3. `invout` 是**只读快照**（不清槽）→ 同名方法连续两次 invoke 会读到上一次的结果
     （v1 的 IsNullOrEmpty("x") 因此读成 1）。改「调用前快照 + 结果必须与快照不同」；
     自证改用两个**不同方法名**（IsNullOrEmpty("")=1 / IsNullOrWhiteSpace("x")=0）。

六读数（顺序 = G-观测面.md §十一 11.3）：
  ① 当前输入 map      InputManager.get_currentInputMapType()（枚举 boxed → +16 i32）
                      + GetCurrentInputMapName()（string）+ 实例字段 m_CurrentInputMapType /
                      m_CacheInputMapType / m_currentActionMapName（type 与 name 不一致时用它定案）
  ② wKey.isPressed    Keyboard.get_current() → get_wKey() → ButtonControl.get_isPressed()
  ③ FocusGuard 计数   statics InputManager（s_playerMoveFocusGuard* 全部字段）
  ④ 守卫诊断串        GetPlayerMoveFocusGuardDiagnostic() → string
  ⑤ 两锁位            statics ignoreLock（0x60 逻辑位）+ `Lens.Gameplay.Modules.BigWorld.PlayerData`
                      `.<playerMouseLock>k__BackingField`（0x470）——**实例路径未定**，本轮记 blocked
  ⑥ PlayerMoveActionNames  statics InputManager（string[] → 元素指针 → 逐条 utf16）

--inject post：PostMessage WM_KEYDOWN/UP 到游戏窗口（**不抢前台**），hold 期间连续采样 ②③；
语义判据（G §十 10.1）= hold 期间 GetIsIdle 1→0 / mainControlPosition 变化。

用法：
  py-run workspace:azupro/raw/azupro/run/k186_input_readings.py --tag r2
  py-run workspace:azupro/raw/azupro/run/k186_input_readings.py --tag r2i --inject post --vk 87 --ms 1500
产物：run/k186_<tag>.json
"""
import ctypes
import json
import os
import re
import struct
import sys
import time
import urllib.request
from ctypes import wintypes as wt

AGENT = "http://127.0.0.1:18781/cmd"
AGENT_ROOT = "http://127.0.0.1:18781/"
RUN = os.path.dirname(os.path.abspath(__file__))
NS_IM = "Lens.Framework.Managers"
CLS_IM = "InputManager"
NS_KB = "UnityEngine.InputSystem"
CLS_KB = "Keyboard"
NS_BTN = "UnityEngine.InputSystem.Controls"
CLS_BTN = "ButtonControl"
NS_PLAYER = "Azur.Gameplay.PlayerModule"
NS_BW = "Lens.Gameplay.Modules.BigWorld"
NS_WORLD = "Lens.Gameplay.Modules.Azur"
CLS_WORLD = "AzurWorld"
TITLE = "AzurPromiliaJP"

GUARD_KEYS = [
    "s_playerMoveFocusGuardActive",
    "s_playerMoveFocusGuardEpoch",
    "s_playerMoveFocusGuardRefocusedFrame",
    "s_playerMoveFocusGuardMapChangedFrame",
    "s_playerMoveFocusGuardSuppressedCount",
    "s_playerMoveFocusGuardPhysicalPassCount",
    "s_playerMoveFocusGuardLastLogFrame",
    "s_playerMoveFocusGuardReleaseNotBeforeTime",
]

MAP_NAMES = {-1: "IgnoreInputMap", 0: "BlanketInputMap", 1: "DefaultUIInputMap", 2: "MainInputMap",
             3: "FishingInputMap", 4: "PageMODMap", 5: "PagePlayerEditInputMap",
             6: "PageHomeEditBagInputMap", 7: "PagePhotoMap", 8: "PageChatInputMap",
             9: "BattleInputMap", 10: "PageBigMapMap", 11: "PageMapCollection",
             12: "InteractionInputMap", 13: "HomeCropMap", 14: "SettingMap", 15: "PetCatch",
             16: "PageBag", 17: "PageHomeBag", 18: "KiBoDuelMap", 19: "KiBoDuelAutoBattle",
             20: "KiBoDuelSummon", 21: "KiBoDuelSkill", 22: "PagePetBox", 23: "PageDialogue",
             24: "PageDialogueBranch", 25: "PagePhotographPoint", 26: "MainPlayableInputMap",
             27: "PageQTE", 28: "PagePhotoTask", 29: "FlyTravel", 30: "PageSituation",
             31: "PagePetDuelFormationNew", 32: "PagePetDuelMain", 33: "PageChat",
             34: "PageWearPet", 35: "PageMultiTeam", 36: "ChiyoPerformance", 37: "PageGiveGift",
             38: "PageHomeCropEditor", 39: "PageHomeCropBox", 40: "PageNestTeam",
             41: "NestSwapSummon", 42: "NestMovement", 43: "PagePopperParty",
             44: "PageGuideInfoWindowMap", 45: "PageQuickItemBar", 46: "PlayableRotatePlate",
             47: "PageRepairJadeGame", 48: "PageMidiShoot", 49: "PlayableJigsawPuzzle",
             50: "CommonInteract", 51: "PageSkyBattle", 52: "PageCoolRunning",
             53: "PageGuideBossInfo", 54: "PageMainMenu", 55: "PageHomeCenter",
             56: "PageHomeExchangeSell", 57: "PageMultipleTeam", 58: "RealTimePetCatch",
             59: "PageWorldMapLv", 60: "PageMusicGame", 61: "PageGachaGiftMap",
             62: "PageBowling", 63: "PageHomeDormQte", 64: "FarmOneStrokeInputMap"}

T0 = time.time()
TAG = time.strftime("%H%M%S")
WAIT = 0
INJECT = "none"
VK = 87          # W
HOLD_MS = 1500
SAMPLES = 10

argv = sys.argv[1:]
i = 0
while i < len(argv):
    a = argv[i]
    if a in ("--tag", "--inject", "--vk", "--ms", "--samples", "--wait") and i + 1 < len(argv):
        v = argv[i + 1]
        if a == "--tag":
            TAG = v
        elif a == "--inject":
            INJECT = v
        elif a == "--vk":
            VK = int(v)
        elif a == "--ms":
            HOLD_MS = int(v)
        elif a == "--samples":
            SAMPLES = max(1, int(v))
        elif a == "--wait":
            WAIT = int(v)
        i += 2
    else:
        i += 1

OUT = os.path.join(RUN, "k186_%s.json" % TAG)
REC = {"tag": TAG, "t0": time.strftime("%Y-%m-%d %H:%M:%S"), "inject": None, "steps": [], "readings": {}}
RECF = open(OUT, "w", encoding="utf-8")

user32 = ctypes.windll.user32
user32.PostMessageW.argtypes = [wt.HWND, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t]
user32.PostMessageW.restype = wt.BOOL
user32.MapVirtualKeyW.argtypes = [ctypes.c_uint, ctypes.c_uint]
user32.MapVirtualKeyW.restype = ctypes.c_uint


def log(msg, **kw):
    o = {"t": round(time.time() - T0, 2), "msg": msg}
    o.update(kw)
    REC["steps"].append(o)
    print("[%6.2fs] %s %s" % (time.time() - T0, msg, json.dumps(kw, ensure_ascii=False)[:600]), flush=True)


def post(obj, timeout=25.0):
    data = json.dumps(obj).encode("utf-8")
    req = urllib.request.Request(AGENT, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read().decode("utf-8", "replace")
    try:
        return json.loads(body)
    except Exception:
        return {"ok": False, "raw": body}


def alive():
    try:
        with urllib.request.urlopen(AGENT_ROOT, timeout=2.0) as r:
            return True, r.read().decode("utf-8", "replace")[:200]
    except Exception as e:
        return False, repr(e)[:120]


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
    if not addr:
        return b""
    try:
        r = post({"cmd": "peek", "addr": hex(int(addr)), "len": str(int(n))}, timeout=8.0)
    except Exception:
        return b""
    try:
        return bytes.fromhex(r.get("hex") or "")
    except Exception:
        return b""


def peek_all(addr, n, chunk=256):
    """agent peek 单次 ≤256 B（peek_json 硬限）→ 分段。"""
    addr = int(addr or 0)
    n = int(n)
    if addr <= 0 or n <= 0:
        return b""
    out = b""
    while len(out) < n:
        take = min(chunk, n - len(out))
        b = peek(addr + len(out), take)
        if not b:
            break
        out += b
        if len(b) < take:
            break
    return out


def read_str(addr):
    """il2cpp string：+0x10 = length(i32) · +0x14 = utf16 chars。"""
    addr = int(addr or 0)
    if addr <= 0:
        return None
    h = peek_all(addr, 0x14)
    if len(h) < 0x14:
        return None
    ln = struct.unpack("<i", h[0x10:0x14])[0]
    if ln < 0 or ln > 4096:
        return "<bad_len=%d>" % ln
    if ln == 0:
        return ""
    b = peek_all(addr + 0x14, ln * 2)
    if len(b) < ln * 2:
        return "<short_read %d/%d>" % (len(b), ln * 2)
    return b.decode("utf-16-le", "replace")


def as_ptr(v):
    if v is None:
        return 0
    if isinstance(v, int):
        return v
    s = str(v)
    m = re.match(r"^0x[0-9a-fA-F]+$", s)
    if m:
        return int(s, 16)
    try:
        return int(s, 0) if s.lstrip("-").isdigit() else 0
    except Exception:
        return 0


def as_int(v):
    if v is None:
        return None
    try:
        return int(str(v), 0)
    except Exception:
        return None


def parse_inv(r):
    raw = str(r.get("raw") or "")
    if raw.startswith("OK "):
        kv = dict(re.findall(r"(\w+)=(\S+)", raw))
        out = dict(r)
        out["parsed"] = kv
        out["ok"] = True
        for k in ("method", "argc", "ret_type", "ret", "exc", "hdr"):
            out[k] = kv.get(k)
        return out
    return r


def _sig(obj):
    try:
        return json.dumps(obj, sort_keys=True, ensure_ascii=False)
    except Exception:
        return str(obj)


def invocation(ns, name, method, obj=0, args="", wait_s=20.0):
    """invoke + invout（异步只读槽）。判据 = method 名匹配 **且** 结果与本调用前的快照不同。"""
    try:
        prev = post({"cmd": "invout"}, timeout=8.0)
    except Exception:
        prev = None
    prev_s = _sig(prev)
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
            if _sig(r) != prev_s:
                return p
            if time.time() - t0 > 1.5:
                return p
        st = str(r.get("state", ""))
        if st not in ("running", "idle", ""):
            return r
        time.sleep(0.2)
    return last or {"ok": False, "error": "timeout"}


def hdr_bytes(r):
    h = str(r.get("hdr") or "")
    if not h:
        return None
    try:
        return bytes.fromhex(h)
    except Exception:
        return None


def boxed_bool(r):
    hb = hdr_bytes(r)
    if hb and len(hb) >= 24:
        return (hb[16 - 8] != 0), "hdr+16"
    ret = str(r.get("ret"))
    if ret in ("0", "1"):
        return (ret == "1"), "ret"
    if ret in ("true", "false"):
        return (ret == "true"), "ret"
    return None, "unknown"


def boxed_i32(r):
    hb = hdr_bytes(r)
    if hb and len(hb) >= 24:
        return struct.unpack("<i", hb[16 - 8:16 - 8 + 4])[0], "hdr+16"
    ret = str(r.get("ret"))
    if re.match(r"^-?\d+$", ret or ""):
        return int(ret), "ret"
    p = as_ptr(ret)
    if p:
        b = peek(p + 16, 4)
        if len(b) == 4:
            return struct.unpack("<i", b)[0], "peek+16"
    return None, "unknown"


def statics_text(ns, name):
    """statics 回执不是合法 JSON（字符串值内引号未转义）→ 原样拿文本。"""
    r = post({"cmd": "statics", "ns": ns, "name": name}, timeout=30.0)
    txt = r.get("raw") if isinstance(r.get("raw"), str) else _sig(r)
    return txt or ""


def statics_fields(ns, name):
    txt = statics_text(ns, name)
    out = {}
    for m in re.finditer(r'"([^"]+)"\s*:\s*"([^"]*)"', txt):
        out[m.group(1)] = m.group(2)
    return out, txt


def gf(ns, name, field, obj=0):
    body = {"cmd": "getfield", "ns": ns, "name": name, "field": field}
    if obj:
        body["obj"] = hex(obj) if isinstance(obj, int) else obj
    return unwrap(post(body, timeout=20.0))


def resolve_my_player_data():
    chain = {}
    st, _ = statics_fields(NS_WORLD, CLS_WORLD)
    chain["AzurWorld_fields"] = len(st)
    pm = as_ptr(st.get("<playerMgr>k__BackingField"))
    chain["playerMgr"] = hex(pm) if pm else None
    if not pm:
        return 0, chain
    r = gf(NS_PLAYER, "PlayerManager", "m_PlayerDataCenter", obj=pm)
    pdc = as_ptr(r.get("value"))
    chain["PlayerDataCenter"] = hex(pdc) if pdc else None
    if not pdc:
        return 0, chain
    r = gf(NS_PLAYER, "PlayerDataCenter", "myPlayerData", obj=pdc)
    mpd = as_ptr(r.get("value"))
    chain["MyPlayerData"] = hex(mpd) if mpd else None
    return mpd, chain


def read_pos(mpd):
    r = invocation(NS_PLAYER, "MyPlayerData", "get_mainControlPosition", obj=mpd, wait_s=12.0)
    p = as_ptr(r.get("ret"))
    out = {"ret": r.get("ret"), "exc": r.get("exc")}
    if p:
        b = peek_all(p, 32)
        out["hex"] = b.hex()
        if len(b) >= 28:
            out["xyz"] = [round(struct.unpack("<f", b[16 + 4 * k:20 + 4 * k])[0], 4) for k in range(3)]
    return out


def read_idle(mpd):
    r = invocation(NS_PLAYER, "MyPlayerData", "GetIsIdle", obj=mpd, wait_s=12.0)
    v, src = boxed_bool(r)
    return {"ret": r.get("ret"), "hdr": r.get("hdr"), "value": v, "src": src, "exc": r.get("exc")}


def read_ispressed(kc):
    r = invocation(NS_BTN, CLS_BTN, "get_isPressed", obj=kc, wait_s=10.0)
    v, src = boxed_bool(r)
    return {"ret": r.get("ret"), "hdr": r.get("hdr"), "value": v, "src": src,
            "exc": r.get("exc"), "ret_type": r.get("ret_type")}


def read_guard(st):
    return {k: st.get(k) for k in GUARD_KEYS}


def parse_action_names(v):
    if not v or not isinstance(v, str):
        return None, v
    m = re.match(r"array\(len=(\d+),hex=([0-9a-fA-F]*)\)", v)
    if not m:
        return None, v
    n = int(m.group(1))
    raw = m.group(2)
    ptrs = []
    take = min(n, 64)
    for k in range(take):
        chunk = raw[k * 16:(k + 1) * 16]
        if len(chunk) < 16:
            break
        ptrs.append(int(chunk, 16))
    names = [read_str(p) for p in ptrs]
    return {"len": n, "ptrs": [hex(p) for p in ptrs], "names": names}, v


def pm_post(hwnd, vk, up=False):
    scan = user32.MapVirtualKeyW(vk, 0)
    if up:
        lp = 0xC0000001 | (scan << 16)
        msg = 0x0101
    else:
        lp = 0x00000001 | (scan << 16)
        msg = 0x0100
    ctypes.set_last_error(0)
    ok = bool(user32.PostMessageW(hwnd, msg, vk, lp))
    err = ctypes.get_last_error()
    return ok, err


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    if WAIT:
        end = time.time() + WAIT
        while time.time() < end:
            ok, info = alive()
            if ok:
                log("agent alive", root=info)
                break
            time.sleep(2.0)
    ok, info = alive()
    log("agent probe", alive=ok, info=info if not ok else "ok")
    if not ok:
        REC["verdict"] = {"blocked": "agent 不在（游戏未起 / 未到注入阶段）"}
        return 2

    # 0.5 工具自证（两个不同方法名，规避 invout 快照同名问题）
    r_empty = invocation("System", "String", "IsNullOrEmpty", args="str:", wait_s=12.0)
    r_non = invocation("System", "String", "IsNullOrWhiteSpace", args="str:x", wait_s=12.0)
    v_empty, src_empty = boxed_bool(r_empty)
    v_non, src_non = boxed_bool(r_non)
    REC["readings"]["tool_selftest"] = {
        "IsNullOrEmpty_empty": {"ret": r_empty.get("ret"), "hdr": r_empty.get("hdr"),
                                "value": v_empty, "src": src_empty},
        "IsNullOrWhiteSpace_x": {"ret": r_non.get("ret"), "hdr": r_non.get("hdr"),
                                 "value": v_non, "src": src_non},
    }
    log("bool selftest", empty=v_empty, empty_src=src_empty, x_isnullorws=v_non, non_src=src_non)

    # 1 statics InputManager（③⑤⑥）
    fields, stxt = statics_fields(NS_IM, CLS_IM)
    REC["readings"]["statics_InputManager"] = {
        "field_count": len(fields),
        "text_len": len(stxt),
        "guard": read_guard(fields),
        "ignoreLock": fields.get("ignoreLock"),
        "PlayerMoveActionNames_raw": fields.get("PlayerMoveActionNames"),
    }
    log("statics InputManager", n=len(fields), text_len=len(stxt),
        ignoreLock=fields.get("ignoreLock"), guard=read_guard(fields))

    names, rawv = parse_action_names(fields.get("PlayerMoveActionNames"))
    REC["readings"]["PlayerMoveActionNames"] = {"parsed": names, "raw": rawv}
    log("PlayerMoveActionNames", names=(names["names"] if names else None), len=(names["len"] if names else None))

    # 2 读数① 当前 map（属性 + 另一拼写 + 实例字段三路）
    r_map = invocation(NS_IM, CLS_IM, "get_currentInputMapType", wait_s=12.0)
    mt, mt_src = boxed_i32(r_map)
    # 连续 3 次采样：判 map 是否随时间 / 焦点变化（r1=2 → r2=0 的矛盾必须拆开）
    map_series = [mt]
    for _ in range(2):
        time.sleep(0.4)
        rr = invocation(NS_IM, CLS_IM, "get_currentInputMapType", wait_s=8.0)
        v, _s = boxed_i32(rr)
        map_series.append(v)
    fg_hwnd = user32.GetForegroundWindow()
    game_hwnd = user32.FindWindowW(None, TITLE)
    fg_info = {"GetForegroundWindow": fg_hwnd, "game_hwnd": game_hwnd,
               "is_game_foreground": bool(game_hwnd) and fg_hwnd == game_hwnd}
    # 另一个拼写（方法版 GetCurrentInputMapType，RVA 0x5D94E80：汇编 = [singleton+0xB8]→instance→[+0x5C]）
    r_map2 = invocation(NS_IM, CLS_IM, "GetCurrentInputMapType", wait_s=12.0)
    mt2, mt2_src = boxed_i32(r_map2)
    r_name = invocation(NS_IM, CLS_IM, "GetCurrentInputMapName", wait_s=12.0)
    name_p = as_ptr(r_name.get("ret"))
    map_name = read_str(name_p) if name_p else None
    r_inst = invocation(NS_IM, CLS_IM, "GetSelfInstance", wait_s=12.0)
    inst = as_ptr(r_inst.get("ret"))
    inst_fields = {}
    if inst:
        for f in ("m_CurrentInputMapType", "m_CacheInputMapType", "m_currentActionMapName", "m_playerInput"):
            r = gf(NS_IM, CLS_IM, f, obj=inst)
            inst_fields[f] = {"value": r.get("value"), "type": r.get("type"), "error": r.get("error")}
    REC["readings"]["map"] = {
        "currentInputMapType": {"ret": r_map.get("ret"), "hdr": r_map.get("hdr"),
                                 "value": mt, "src": mt_src, "name": MAP_NAMES.get(mt)},
        "series": map_series,
        "series_names": [MAP_NAMES.get(x) for x in map_series],
        "foreground": fg_info,
        "GetCurrentInputMapType": {"ret": r_map2.get("ret"), "hdr": r_map2.get("hdr"),
                                   "value": mt2, "src": mt2_src},
        "GetCurrentInputMapName": {"ret": r_name.get("ret"), "ptr": hex(name_p) if name_p else None,
                                   "value": map_name},
        "GetSelfInstance": {"ret": r_inst.get("ret"), "ptr": hex(inst) if inst else None},
        "instance_fields": inst_fields,
    }
    log("map", type=mt, type_name=MAP_NAMES.get(mt), name=map_name, instance=inst_fields)

    # 3 链 MyPlayerData（语义判据）
    mpd, chain = resolve_my_player_data()
    REC["readings"]["chain"] = chain
    log("chain", **chain)

    # 4 读数⑤ 两锁位（ignoreLock 已有；playerMouseLock 需要 Lens PlayerData 实例 → 本轮 blocked）
    locks = {"ignoreLock": fields.get("ignoreLock"),
             "playerMouseLock": {"status": "blocked",
                                 "why": "需要 Lens.Gameplay.Modules.BigWorld.PlayerData 实例；"
                                        "MyPlayerData 是 Azur.Gameplay.PlayerModule 体系（不同类）",
                                 "candidates": ["反编译 PlayerInputSystem.OnManualUpdate 看 IsInputLocked 参数来源",
                                                "scanmem klass=Lens...PlayerData（有 AV 风险，需先验对象头）"]}}
    REC["readings"]["locks"] = locks
    log("locks", **locks)

    # 5 读数④ 诊断串
    r_diag = invocation(NS_IM, CLS_IM, "GetPlayerMoveFocusGuardDiagnostic", wait_s=12.0)
    dp = as_ptr(r_diag.get("ret"))
    diag = read_str(dp) if dp else None
    REC["readings"]["diagnostic"] = {"ret": r_diag.get("ret"), "ptr": hex(dp) if dp else None,
                                     "value": diag, "exc": r_diag.get("exc")}
    log("diagnostic", value=diag)

    # 6 读数② Keyboard.current → wKey → isPressed（baseline）
    r_kb = invocation(NS_KB, CLS_KB, "get_current", wait_s=12.0)
    kb = as_ptr(r_kb.get("ret"))
    kc = 0
    if kb:
        r_kc = invocation(NS_KB, CLS_KB, "get_wKey", obj=kb, wait_s=12.0)
        kc = as_ptr(r_kc.get("ret"))
    base = read_ispressed(kc) if kc else {"value": None, "src": "no_keycontrol"}
    REC["readings"]["keyboard"] = {
        "current": {"ret": r_kb.get("ret"), "ptr": hex(kb) if kb else None},
        "wKey_ptr": hex(kc) if kc else None,
        "isPressed_baseline": base,
    }
    log("isPressed baseline", **base)

    # 7 可选注入：PostMessage（不抢前台）
    inject_rec = None
    if INJECT == "post":
        hwnd = user32.FindWindowW(None, TITLE)
        REC["inject"] = {"mode": "post", "hwnd": hwnd, "vk": VK, "ms": HOLD_MS, "samples": SAMPLES}
        log("inject post", hwnd=hwnd)
        if not hwnd:
            REC["inject"]["error"] = "window not found"
        else:
            guard_before = read_guard(fields)
            idle_before = read_idle(mpd) if mpd else None
            pos_before = read_pos(mpd) if mpd else None
            down, down_err = pm_post(hwnd, VK, up=False)
            log("post WM_KEYDOWN", ok=down, err=down_err)
            samples = []
            interval = max(0.02, (HOLD_MS / 1000.0) / SAMPLES)
            for k in range(SAMPLES):
                time.sleep(interval)
                s = read_ispressed(kc) if kc else {"value": None}
                samples.append({"i": k, "isPressed": s.get("value"), "src": s.get("src"), "ret": s.get("ret")})
            up, up_err = pm_post(hwnd, VK, up=True)
            log("post WM_KEYUP", ok=up, err=up_err)
            time.sleep(0.3)
            after = read_ispressed(kc) if kc else {"value": None}
            fields2, _ = statics_fields(NS_IM, CLS_IM)
            guard_after = read_guard(fields2)
            idle_after = read_idle(mpd) if mpd else None
            pos_after = read_pos(mpd) if mpd else None
            suppress_before = as_int((guard_before or {}).get("s_playerMoveFocusGuardSuppressedCount") or 0) or 0
            suppress_after = as_int((guard_after or {}).get("s_playerMoveFocusGuardSuppressedCount") or 0) or 0
            phys_before = as_int((guard_before or {}).get("s_playerMoveFocusGuardPhysicalPassCount") or 0) or 0
            phys_after = as_int((guard_after or {}).get("s_playerMoveFocusGuardPhysicalPassCount") or 0) or 0
            inject_rec = {
                "hwnd": hwnd, "vk": VK, "down_ok": down, "down_err": down_err,
                "up_ok": up, "up_err": up_err,
                "samples": samples,
                "isPressed_after": after,
                "guard_before": guard_before, "guard_after": guard_after,
                "suppressed_delta": suppress_after - suppress_before,
                "physical_pass_delta": phys_after - phys_before,
                "idle_before": idle_before, "idle_after": idle_after,
                "pos_before": pos_before, "pos_after": pos_after,
            }
            REC["inject"].update(inject_rec)
            log("inject result",
                pressed_any=any(x.get("isPressed") for x in samples),
                suppressed_delta=inject_rec["suppressed_delta"],
                physical_pass_delta=inject_rec["physical_pass_delta"],
                idle_before=(idle_before or {}).get("value"),
                idle_after=(idle_after or {}).get("value"))

    # 8 汇总
    verdict = {
        "map_type": mt,
        "map_type_name": MAP_NAMES.get(mt),
        "map_name": map_name,
        "map_is_main": (mt == 2) if mt is not None else None,
        "map_name_consistent": (bool(map_name) and "MainInput" in (map_name or "")),
        "isPressed_baseline": base.get("value"),
        "pressed_during_hold": (any(x.get("isPressed") for x in (inject_rec or {}).get("samples", []))
                                if inject_rec else None),
        "guard": REC["readings"]["statics_InputManager"]["guard"],
        "ignoreLock": fields.get("ignoreLock"),
        "playerMouseLock": None,
        "playerMouseLock_status": "blocked",
        "action_names": (names or {}).get("names"),
        "diagnostic": diag,
        "bool_selftest_ok": (v_empty is True and v_non is False),
    }
    REC["verdict"] = verdict
    print("\n===== VERDICT =====")
    print(json.dumps(verdict, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    rc = 0
    try:
        rc = main()
    finally:
        try:
            json.dump(REC, RECF, ensure_ascii=False, indent=1)
            RECF.close()
            print("out=%s" % OUT)
        except Exception:
            pass
    sys.exit(rc if isinstance(rc, int) else 0)
