# -*- coding: utf-8 -*-
"""k190_forbid_read.py — todo #136「forbid reason 归因 + 解除实验」上机一次封口。

为什么需要：静态段（2026-12-05 06:45–07:10）已证客户端处于 ForbidInput 生效状态
（map 停在 BlanketInputMap(0)，m_CacheInputMapType=2），但 **reason 是哪个 / 有几个** 未取。
注入前置 = IsForbid=false 且 map(0x5C)=2（G-观测面.md §11.6）。

只读（默认，一次起游戏 ≈60–90 s）：
  ① IsForbid() / IsInputSystemForbid() / IsForceDisable()            —— 三个总闸
  ② GetForbidInput(reason) × 31（正序 + 逆序两轮交叉）                —— 哪些 reason 生效（核心）
  ③ GetForbidReason() 指针 + 候选偏移 count 试探                      —— 第三方交叉（推断档）
  ④ GetCurrentInputMapType() / GetCacheInputMapType() / GetCurrentInputMapName()
     + InputManager 实例字段 m_CurrentInputMapType / m_CacheInputMapType / m_currentActionMapName
  ⑤ GetPlayerMoveFocusGuardDiagnostic() 串（hasAction / wasd / settleRemaining）
  ⑥ CheckCurrentInputMapHasAction(<候选名>) × N
  ⑦ statics InputManager：guard 六字段 + ignoreLock + PlayerMoveActionNames 原始值

可选写（--clean 18,22）：
  ForceCleanForbidInput(reason) → 重读 ①②④⑥ → 判「清后 IsForbid=false 且 map=2」

为什么不用「读 HashSet 内存」：布局未验（+0x10 buckets / +0x18 count 是从 Dictionary 猜的），
peek 垃圾值会误导；GetForbidInput 是公开 API（汇编 = HashSet.Contains，已静态确认 0x5D95220）。
串位防护：同名方法连续 invoke 可能读到上一次快照（invout 是只读槽）→
  两轮方向相反 + 每项标 same_as_prev；两轮不一致记 unstable，不下结论。

判据（写回 G §11.6 / F 记录）：
  - active 非空 且 IsForbid()=true            → 「客户端自己禁输入」实锤（把条件态升 verified）
  - clean 后 IsForbid()=false 且 0x5C=2       → 注入前置达成
  - clean 后 0x5C 仍 0                        → 还有别的 reason 或 SetInputmap 分支 A 生效
  - 全部 false 且 IsForbid()=false            → 与上机六读数（0x5C=0 / name=BlanketInput）矛盾，
                                                 转「观测面或时机」排查，不硬下结论

用法：
  py-run workspace:azupro/raw/azupro/run/k190_forbid_read.py --tag fr1
  py-run workspace:azupro/raw/azupro/run/k190_forbid_read.py --tag fr1 --wait 120
  py-run workspace:azupro/raw/azupro/run/k190_forbid_read.py --tag fr1 --clean 18,22
  py-run workspace:azupro/raw/azupro/run/k190_forbid_read.py --tag fr1 --names "Move,PlayerMove"
产物：run/k190_<tag>.json（逐步 steps + readings + verdict）
"""
import json
import os
import re
import struct
import sys
import time
import urllib.request

AGENT = "http://127.0.0.1:18781/cmd"
AGENT_ROOT = "http://127.0.0.1:18781/"
RUN = os.path.dirname(os.path.abspath(__file__))
NS_IM = "Lens.Framework.Managers"
CLS_IM = "InputManager"
NS_TASK = "Azur.Gameplay.Task"
CLS_TASK = "TaskManager"
NS_AZW = "Lens.Gameplay.Modules.Azur"
CLS_AZW = "AzurWorld"
NS_TS = "Lens.Gameplay.UI"
CLS_TS = "TaskStore"

REASONS = [
    "Common", "QQSpeedGameStart", "ReviveHeros", "PetCatch", "PlayStory", "PlayNoUIStory",
    "EggTakeup", "LuaPageForbid", "MountRequest", "PlayTimeline", "BattleField", "ReEnterDungeon",
    "Task", "TaskPlayCamera", "AirWall", "OpenChest", "RogueDugeon", "Fondle", "UILoading",
    "CountDown", "Cutin", "WorldCamera", "PagePopup", "Playable", "CulDungeon",
    "RuntimeDebugWindow", "GMPanel", "TaskRecovery", "SwitchWalkMove",
    "WorldInteractAnimation", "KiboTransform",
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

DEFAULT_NAMES = ["Move", "PlayerMove", "MoveAction", "PlayerMoveAction", "MoveInput", "PlayerMoveInput"]

T0 = time.time()
TAG = time.strftime("%H%M%S")
WAIT = 0
CLEAN = []
NAMES = list(DEFAULT_NAMES)

argv = sys.argv[1:]
i = 0
while i < len(argv):
    a = argv[i]
    if a in ("--tag", "--wait", "--clean", "--names") and i + 1 < len(argv):
        v = argv[i + 1]
        if a == "--tag":
            TAG = v
        elif a == "--wait":
            WAIT = int(v)
        elif a == "--clean":
            CLEAN = [int(x, 0) for x in v.split(",") if x.strip()]
        elif a == "--names":
            NAMES = [x.strip() for x in v.split(",") if x.strip()]
        i += 2
    else:
        i += 1

OUT = os.path.join(RUN, "k190_%s.json" % TAG)
REC = {"tag": TAG, "t0": time.strftime("%Y-%m-%d %H:%M:%S"), "clean": CLEAN,
       "names": NAMES, "steps": [], "readings": {}, "verdict": {}}
RECF = open(OUT, "w", encoding="utf-8")


def log(msg, **kw):
    o = {"t": round(time.time() - T0, 2), "msg": msg}
    o.update(kw)
    REC["steps"].append(o)
    print("[%6.2fs] %s %s" % (time.time() - T0, msg, json.dumps(kw, ensure_ascii=False)[:400]), flush=True)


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
    if re.match(r"^0x[0-9a-fA-F]+$", s):
        return int(s, 16)
    try:
        return int(s, 0) if s.lstrip("-").isdigit() else 0
    except Exception:
        return 0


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


def invocation(ns, name, method, obj=0, args="", wait_s=20.0, settle=1.5):
    """invoke + invout（异步只读槽）。判据 = method 名匹配 且 结果与本调用前的快照不同。

    settle: 同名同值时的兜底等待（秒）—— 串位风险由此参数控制（越小越快越可能读到旧值）。
    """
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
            if time.time() - t0 > settle:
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
    """agent: hdr = 对象 +8..+32 的 24 B；值类型在对象 +16 → hdr[8]。
    （汇编：bool 读 *(r+16)；int32 读 *(i32*)(r)+4 = 字节 +16）"""
    hb = hdr_bytes(r)
    if hb and len(hb) >= 9:
        return (hb[8] != 0), "hdr+16"
    ret = str(r.get("ret"))
    if ret in ("0", "1"):
        return (ret == "1"), "ret"
    if ret in ("true", "false"):
        return (ret == "true"), "ret"
    return None, "unknown"


def boxed_i32(r):
    hb = hdr_bytes(r)
    if hb and len(hb) >= 12:
        return struct.unpack("<i", hb[8:12])[0], "hdr+16"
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


def read_static_field(ns, name, field):
    """getfield 不带 obj 时走静态分支（agent: flags & 0x10 → field_static_get_value）。
    statics 命令对数组显示 "null" 有两种成因（指针 null / array_addr_with_size 缺），
    这里拿原始值：返回 0x... = 非 null；"null" = 真 null。"""
    r = unwrap(post({"cmd": "getfield", "ns": ns, "name": name, "field": field}, timeout=20.0))
    return {"field": field, "value": r.get("value"), "type": r.get("type"), "error": r.get("error")}


def read_array_strings(ptr, maxn=32):
    """Il2CppArray：obj 16 B + bounds 8 B → +0x18 长度(u64) → +0x20 元素（pointer 数组，每元素 8 B）。"""
    ptr = int(ptr or 0)
    if ptr <= 0:
        return None
    h = peek_all(ptr, 0x20)
    if len(h) < 0x20:
        return {"error": "short_header"}
    n = struct.unpack("<Q", h[0x18:0x20])[0]
    if n > 4096:
        return {"len": n, "error": "bad_len"}
    take = min(int(n), maxn)
    out = {"len": int(n), "names": []}
    if take <= 0:
        return out
    elems = peek_all(ptr + 0x20, take * 8)
    if len(elems) < take * 8:
        out["error"] = "short_elems"
        return out
    for k in range(take):
        p = struct.unpack("<Q", elems[k * 8:(k + 1) * 8])[0]
        out["names"].append(read_str(p))
    return out


def read_bool(ns, name, method, args="", obj=0, wait_s=12.0, settle=1.5):
    r = invocation(ns, name, method, args=args, obj=obj, wait_s=wait_s, settle=settle)
    v, src = boxed_bool(r)
    return {"method": method, "args": args, "ret": r.get("ret"), "hdr": r.get("hdr"),
            "value": v, "src": src, "exc": r.get("exc"),
            "err": r.get("raw") if not r.get("method") else None}


def read_i32(ns, name, method, args="", obj=0, wait_s=12.0, settle=1.5):
    r = invocation(ns, name, method, args=args, obj=obj, wait_s=wait_s, settle=settle)
    v, src = boxed_i32(r)
    return {"method": method, "ret": r.get("ret"), "hdr": r.get("hdr"),
            "value": v, "src": src, "exc": r.get("exc")}


def read_str_ret(ns, name, method, args="", obj=0, wait_s=12.0):
    r = invocation(ns, name, method, args=args, obj=obj, wait_s=wait_s)
    p = as_ptr(r.get("ret"))
    return {"method": method, "ret": r.get("ret"), "ptr": hex(p) if p else None,
            "value": read_str(p) if p else None, "exc": r.get("exc")}


def read_reason_pass(settle=1.0):
    """31 个 reason 逐个 GetForbidInput(r) -> bool。返回 {idx: {...}}，含 same_as_prev 标记。"""
    out = {}
    prev_val = None
    for idx in range(len(REASONS)):
        d = read_bool(NS_IM, CLS_IM, "GetForbidInput", args=str(idx), settle=settle)
        d["name"] = REASONS[idx]
        d["same_as_prev"] = (d["value"] is not None and d["value"] == prev_val)
        prev_val = d["value"]
        out[idx] = d
        if d["value"]:
            log("forbid reason ACTIVE", idx=idx, name=REASONS[idx], ret=d["ret"], hdr=d["hdr"])
    return out


def read_task_face():
    """任务面（D-静态反编译面/14 §四十，纯只读）：AzurWorld.<TaskMgr> → TaskManager → TaskStore。

    判据：m_executeTaskList len == 0 且 m_nowPlayId == 0 ⇒ 任务面空（gate 无 9853，
    D/14 §三十七）；若 len > 0 则任务真在跑，`contentType=16600`（任务 106002）会创建
    `TaskEntityPackageDownloadComplete`（D/14 §三十九）。
    """
    out = {}
    r = read_static_field(NS_AZW, CLS_AZW, "<TaskMgr>k__BackingField")
    out["azurworld_taskmgr"] = r
    tm = as_ptr(r.get("value"))
    out["taskmgr_ptr"] = hex(tm) if tm else None
    if not tm:
        log("task face", note="AzurWorld.<TaskMgr> 空（未初始化 / 未进游戏）", raw=r.get("value"))
        return out
    for f in ("m_nowPlayId", "m_hasPlayTask", "m_isInitialTaskExecution",
              "m_hasInitialTaskLoadCompleted", "m_taskCore"):
        d = gf(NS_TASK, CLS_TASK, f, obj=tm)
        out[f] = {"value": d.get("value"), "type": d.get("type"), "error": d.get("error")}
    # 🔴 2026-12-06 更正：`<m_taskStore>k__BackingField` 不在 TaskManager 上（dump.cs L1183037 = TaskBaseHandle 的字段），
    # 上机两轮均回 field_not_found ⇒ 旧读法结构性不可能有值。判「任务面空不空」改用 TaskManager 自己的容器：
    # m_executeIdList(0x68) / m_refreshIdList(0x70) / m_exeTaskQueue(0x88)（dump.cs L1183441-1183445）。
    for f in ("m_executeIdList", "m_refreshIdList"):
        d = gf(NS_TASK, CLS_TASK, f, obj=tm)
        rec = {"value": d.get("value"), "type": d.get("type"), "error": d.get("error")}
        p = as_ptr(d.get("value"))
        if p:
            h = peek_all(p, 0x20)
            if len(h) >= 0x1C:
                rec["len_at_0x18"] = struct.unpack("<i", h[0x18:0x1C])[0]
        out[f] = rec
    # `m_exeTaskQueue` 是 `TaskQueue`（类，非 List）——只留指针，不读 +0x18 长度
    # （2026-12-06 ts3 实测：读 +0x18 得 308024960 垃圾值 ⇒ 该口径不可用，不进判据）
    d = gf(NS_TASK, CLS_TASK, "m_exeTaskQueue", obj=tm)
    out["m_exeTaskQueue"] = {"value": d.get("value"), "type": d.get("type"), "error": d.get("error")}
    core = as_ptr((out.get("m_taskCore") or {}).get("value"))
    out["taskcore_ptr"] = hex(core) if core else None
    log("task face", tm=out["taskmgr_ptr"], nowPlay=out.get("m_nowPlayId"),
        hasPlay=out.get("m_hasPlayTask"), core=out["taskcore_ptr"],
        execLen=(out.get("m_executeIdList") or {}).get("len_at_0x18"),
        queueLen=(out.get("m_exeTaskQueue") or {}).get("len_at_0x18"))
    return out


def read_all(tag_prefix):
    """读一组（map 三口径 + 总闸 + 诊断串 + means）。"""
    bucket = {"tag": tag_prefix}
    bucket["IsForbid"] = read_bool(NS_IM, CLS_IM, "IsForbid")
    bucket["IsInputSystemForbid"] = read_bool(NS_IM, CLS_IM, "IsInputSystemForbid")
    bucket["IsForceDisable"] = read_bool(NS_IM, CLS_IM, "IsForceDisable")
    log("gates", **{k: (bucket[k]["value"], bucket[k]["src"], bucket[k]["hdr"], bucket[k]["err"])
                    for k in ("IsForbid", "IsInputSystemForbid", "IsForceDisable")})

    bucket["map_type_method"] = read_i32(NS_IM, CLS_IM, "GetCurrentInputMapType")
    bucket["map_cache_method"] = read_i32(NS_IM, CLS_IM, "GetCacheInputMapType")
    bucket["map_name"] = read_str_ret(NS_IM, CLS_IM, "GetCurrentInputMapName")
    bucket["map_property"] = read_i32(NS_IM, CLS_IM, "get_currentInputMapType")

    r_inst = invocation(NS_IM, CLS_IM, "GetSelfInstance", wait_s=12.0)
    inst = as_ptr(r_inst.get("ret"))
    bucket["instance"] = {"ret": r_inst.get("ret"), "ptr": hex(inst) if inst else None}
    inst_fields = {}
    if inst:
        for f in ("m_CurrentInputMapType", "m_CacheInputMapType", "m_currentActionMapName", "m_playerInput"):
            r = gf(NS_IM, CLS_IM, f, obj=inst)
            inst_fields[f] = {"value": r.get("value"), "type": r.get("type"), "error": r.get("error")}
    bucket["instance_fields"] = inst_fields

    mt = bucket["map_type_method"]["value"]
    mc = bucket["map_cache_method"]["value"]
    log("map", method=mt, method_name=MAP_NAMES.get(mt), cache=mc, cache_name=MAP_NAMES.get(mc),
        name=bucket["map_name"]["value"], prop=bucket["map_property"]["value"],
        inst=inst_fields)

    bucket["diagnostic"] = read_str_ret(NS_IM, CLS_IM, "GetPlayerMoveFocusGuardDiagnostic")
    log("diagnostic", value=bucket["diagnostic"]["value"])

    # 鼠标锁侧链（Gameplay.Modules.BigWorld.MouseLockInputAction）——playerMouseLock 的上游
    bucket["bHasInputLock"] = read_bool("Gameplay.Modules.BigWorld", "MouseLockInputAction", "get_bHasInputLock")
    bucket["setInputLocks"] = read_static_field("Gameplay.Modules.BigWorld", "MouseLockInputAction", "s_setInputLocks")
    ap2 = as_ptr(bucket["setInputLocks"].get("value"))
    if ap2:
        h = peek_all(ap2, 0x28)
        if len(h) >= 0x28:
            bucket["setInputLocks_count_at_0x20"] = struct.unpack("<i", h[0x20:0x24])[0]
    log("bHasInputLock", value=bucket["bHasInputLock"]["value"], ret=bucket["bHasInputLock"]["ret"],
        set_ptr=bucket["setInputLocks"].get("value"), set_count=bucket.get("setInputLocks_count_at_0x20"))

    arr = read_static_field(NS_IM, CLS_IM, "PlayerMoveActionNames")
    bucket["PlayerMoveActionNames_getfield"] = arr
    move_names = []
    ap = as_ptr(arr.get("value"))
    if ap:
        parsed = read_array_strings(ap)
        bucket["PlayerMoveActionNames_array"] = parsed
        if parsed and parsed.get("names"):
            move_names = [x for x in parsed["names"] if x]
    log("PlayerMoveActionNames", getfield=arr.get("value"), type=arr.get("type"),
        parsed=bucket.get("PlayerMoveActionNames_array"))

    has_action = {}
    for nm in move_names + [x for x in NAMES if x not in move_names]:
        d = read_bool(NS_IM, CLS_IM, "CheckCurrentInputMapHasAction", args="str:" + nm)
        d["name"] = nm
        has_action[nm] = d
        log("CheckCurrentInputMapHasAction", name=nm, value=d["value"], ret=d["ret"], hdr=d["hdr"])
    bucket["has_action"] = has_action
    return bucket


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
        RECF.write(json.dumps(REC, ensure_ascii=False, indent=1))
        RECF.close()
        return 2

    # 0.5 工具自证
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

    # 1 statics（guard / ignoreLock / names）
    fields, stxt = statics_fields(NS_IM, CLS_IM)
    REC["readings"]["statics_InputManager"] = {
        "field_count": len(fields),
        "text_len": len(stxt),
        "guard": {k: fields.get(k) for k in GUARD_KEYS},
        "ignoreLock": fields.get("ignoreLock"),
        "PlayerMoveActionNames_raw": fields.get("PlayerMoveActionNames"),
    }
    log("statics", n=len(fields), ignoreLock=fields.get("ignoreLock"),
        guard={k: fields.get(k) for k in GUARD_KEYS})

    # 2 只读一组
    base = read_all("before")
    REC["readings"]["before"] = base
    is_forbid = base["IsForbid"]["value"]

    # 2.5 任务面（D/14 §四十；纯只读）——判「任务面是否空」（gate 无 9853 ⇒ execLen=0）
    REC["readings"]["task_face"] = read_task_face()

    # 3 31 reason 两轮（正序 + 逆序）
    rec = {"pass1": None, "pass2": None, "active": [], "unstable": []}
    if is_forbid is False:
        rec["skipped"] = "IsForbid()=false ⇒ 31 个 reason 必全 false（集合 count>0 才 true），不逐个问"
        log("reasons skipped", why=rec["skipped"])
    else:
        p1 = read_reason_pass(settle=1.0)
        rec["pass1"] = {str(k): {"name": v["name"], "value": v["value"], "src": v["src"],
                                 "same_as_prev": v["same_as_prev"], "ret": v["ret"], "hdr": v["hdr"]}
                        for k, v in p1.items()}
        log("reasons pass1 done", active=[REASONS[k] for k, v in p1.items() if v["value"]])
        # 逆序第二轮（串位防护：方向相反）
        p2 = {}
        prev_val = None
        for idx in range(len(REASONS) - 1, -1, -1):
            d = read_bool(NS_IM, CLS_IM, "GetForbidInput", args=str(idx), settle=1.0)
            d["name"] = REASONS[idx]
            d["same_as_prev"] = (d["value"] is not None and d["value"] == prev_val)
            prev_val = d["value"]
            p2[idx] = d
        rec["pass2"] = {str(k): {"name": v["name"], "value": v["value"], "src": v["src"],
                                 "same_as_prev": v["same_as_prev"], "ret": v["ret"], "hdr": v["hdr"]}
                        for k, v in p2.items()}
        log("reasons pass2 done", active=[REASONS[k] for k, v in p2.items() if v["value"]])
        for idx in range(len(REASONS)):
            a = p1[idx]["value"]
            b = p2[idx]["value"]
            if a is True and b is True:
                rec["active"].append({"idx": idx, "name": REASONS[idx]})
            elif a != b:
                rec["unstable"].append({"idx": idx, "name": REASONS[idx], "pass1": a, "pass2": b})
        # 第三方交叉：GetForbidReason 指针 + 候选偏移 count 试探（推断档）
        r_reasons = invocation(NS_IM, CLS_IM, "GetForbidReason", wait_s=12.0)
        rp = as_ptr(r_reasons.get("ret"))
        probe = {"ptr": hex(rp) if rp else None, "ret": r_reasons.get("ret"), "offsets": {}}
        if rp:
            for off in (0x10, 0x18, 0x20, 0x24, 0x28, 0x2C, 0x30, 0x38):
                b = peek(rp + off, 4)
                if len(b) == 4:
                    probe["offsets"][hex(off)] = struct.unpack("<i", b)[0]
        rec["hashset_probe"] = probe
        log("GetForbidReason", ptr=probe["ptr"], offsets=probe["offsets"])
        rec["reason_count_declared"] = len(rec["active"])
    REC["readings"]["reasons"] = rec

    # 4 可选写：clean → 重读
    if CLEAN:
        clean_rec = []
        for r in CLEAN:
            pre = read_bool(NS_IM, CLS_IM, "GetForbidInput", args=str(r), settle=1.0)
            r_cl = invocation(NS_IM, CLS_IM, "ForceCleanForbidInput", args=str(r), wait_s=15.0)
            post_ = read_bool(NS_IM, CLS_IM, "GetForbidInput", args=str(r), settle=1.0)
            d = {"reason": r, "name": REASONS[r] if 0 <= r < len(REASONS) else "?",
                 "pre": pre["value"], "post": post_["value"],
                 "clean_ret": r_cl.get("ret"), "clean_raw": str(r_cl.get("raw"))[:160],
                 "clean_exc": r_cl.get("exc")}
            clean_rec.append(d)
            log("clean", **d)
        REC["readings"]["clean"] = clean_rec
        after = read_all("after")
        REC["readings"]["after"] = after

    # 5 verdict
    v = {}
    before_mt = REC["readings"]["before"]["map_type_method"]["value"]
    before_mc = REC["readings"]["before"]["map_cache_method"]["value"]
    v["is_forbid_before"] = is_forbid
    v["map_current_before"] = before_mt
    v["map_cache_before"] = before_mc
    v["bHasInputLock_before"] = (REC["readings"]["before"].get("bHasInputLock") or {}).get("value")
    v["setInputLocks_count_before"] = REC["readings"]["before"].get("setInputLocks_count_at_0x20")
    v["active_reasons"] = [x["name"] for x in rec.get("active") or []]
    v["unstable_reasons"] = rec.get("unstable") or []
    tf = REC["readings"].get("task_face") or {}
    v["task_face_exec_len"] = (tf.get("m_executeIdList") or {}).get("len_at_0x18")
    v["task_face_now_play_id"] = (tf.get("m_nowPlayId") or {}).get("value")
    v["task_face_empty"] = (v["task_face_exec_len"] == 0)
    if "after" in REC["readings"]:
        af = REC["readings"]["after"]
        v["is_forbid_after"] = af["IsForbid"]["value"]
        v["map_current_after"] = af["map_type_method"]["value"]
        v["map_cache_after"] = af["map_cache_method"]["value"]
        v["bHasInputLock_after"] = (af.get("bHasInputLock") or {}).get("value")
        v["setInputLocks_count_after"] = af.get("setInputLocks_count_at_0x20")
        v["inject_precondition_after"] = (
            af["IsForbid"]["value"] is False and af["map_type_method"]["value"] in (2, 26))
    else:
        v["inject_precondition_before"] = (is_forbid is False and before_mt in (2, 26))
    if is_forbid is True and not rec.get("active") and not rec.get("skipped"):
        v["note"] = "IsForbid=true 但两轮都未命中任何 reason —— 转观测面排查（或 reason 枚举外值）"
    REC["verdict"] = v
    log("VERDICT", **v)

    RECF.write(json.dumps(REC, ensure_ascii=False, indent=1))
    RECF.flush()
    RECF.close()
    print("out=%s" % OUT, flush=True)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        import traceback
        traceback.print_exc()
        try:
            REC["verdict"] = {"exception": repr(e)[:300]}
            RECF.write(json.dumps(REC, ensure_ascii=False, indent=1))
            RECF.close()
        except Exception:
            pass
        sys.exit(1)
