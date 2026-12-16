# -*- coding: utf-8 -*-
"""azupro gate 服务端 v1：KCP 应答 + Gate 握手（X25519/HKDF）+ GCM 帧收发。

v0.9.9 升级（todo #54）：
- 启动加载/生成服务端 X25519 密钥对（run/gate_server_x25519.json 持久，重连 pub 不变）
- 5001 CSEnterGame → 解析 clientPublicKey（字段 43）/ cryptoVersion（字段 27）
- 回 5014 SCEnterGameToken：字段 5 crypto_version=3 + 字段 7 server_public_key=真 32 B
- 按 D §七 公式算 40 B material（c2s||s2c），落 run/gate_material.json
- flag&4（GCM）帧 → GateGcmCipher.Open 解密（D §八），`gcm_open_ok` 为判据

用法：python gate_server.py [--reply-token] [--gcm-echo] [--ack-only]
判据：客户端加密帧可解 = 日志出现 gcm_open_ok（含明文 msgId/body）。
"""
import hashlib
import json
import os
import socket
import struct
import subprocess
import sys
import threading
import time

import gate_crypto as gc
import accounts as acct
import msgcat as mc
import replies as rp

LOG = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\gate_server.jsonl"
RUN_DIR = os.path.dirname(os.path.abspath(__file__))
for _i, _a in enumerate(sys.argv):
    if _a == "--log" and _i + 1 < len(sys.argv):
        LOG = os.path.abspath(sys.argv[_i + 1])
os.makedirs(os.path.dirname(LOG), exist_ok=True)
LOCK = threading.Lock()
# 连接台账（2026-12-09）：每条 TCP 连接一个自增 conn id；log() 从线程局部变量
# 自动给该连接的所有事件打 conn + el_ms（相对 accept 的毫秒），
# 让「10 s 断开」这类周期判据从日志一次读全，不必再靠猜。
_TLS = threading.local()
CONN_SEQ = [0]

CMD_PUSH = 81
CMD_ACK = 82
CMD_WASK = 83
CMD_WINS = 84
PREFIX = 8
HDR = 24
REPLY = "--reply" in sys.argv
REPLY_TOKEN = "--reply-token" in sys.argv
# --reply-chain：5014 之后再连发 5015 SCEnterGameType + 5011 SCEnterGameCallbackStart
# （假设：客户端 5014 派生换钥后在等服务器下发后续消息，10 s 无数据即 ShowNetCommonTip）
REPLY_CHAIN = "--reply-chain" in sys.argv
# --reply-enter-game：5014 之后再发一帧 SCEnterGame（msgId=5001，GCM 封装）。
# 依据：DealGameEnter/OutterEnterGame 的入参类 = Protocal.Cs.SCEnterGame（槽 0x191346270 实读）；
# SCEnterGame 在 CSProtoIDType 枚举里无独立项 → 复用 CSProtoEnterGame=5001；字段号 pbmeta 实读 1..14。
REPLY_ENTER_GAME = "--reply-enter-game" in sys.argv
# --ab-data：SCEnterGame 字段 1 data 的 A/B 对照（默认关，不改既有行为）。
# A（第 1 次 5001）= `0A 02 1A 00`（PlayerData{ heros_info: PlayerHerosInfo{} }，已验证不 NRE）；
# B（第 2 次起）= `0A 00`（空 PlayerData，已知必触发 SkillService.EnterGameHandler NRE）。
# 判据：B 出 NRE 而 A 不出 ⇒ handler 在跑 + A 的类型假设成立；两次都不出 ⇒ data 被整段跳过，tag=3 要重审。
AB_DATA = "--ab-data" in sys.argv
AB_N = [0]
# --conn-ttl <秒>：单条 TCP 连接的服务端寿命上限（默认 60；<=0 = 不限，靠客户端自己关）。
# 为什么要有：2026-12-09 定位 10 s 环为客户端遮罩超时后，验证判据是「dur > 60 s」——
#   gate 自己的 60 s 上限会先踢掉长连接，把「客户端是否会长连」误判成「还是不行」。
# 历史遗留：`close_reason` 仍写 "gate_timeout60"（k211 的 reason 枚举按该串），真实 TTL 见 `tcp_closed.ttl`。
CONN_TTL = 60
for _i, _a in enumerate(sys.argv):
    if _a == "--conn-ttl" and _i + 1 < len(sys.argv):
        CONN_TTL = int(sys.argv[_i + 1])
# --time-skew <秒>：SCEnterGame 字段 4 `time` 加偏移（默认 0，不改既有行为）。
# 判据：偏移生效后客户端 `TimeUtility.get_NowServer()` 与本地差 ≈ 偏移值（证明 SyncServerTime 读的是我们下发的 time），
# 偏移 0 时差 ≈ 0。只影响时间字段，不动其它字段。
TIME_SKEW = 0
for _i, _a in enumerate(sys.argv):
    if _a == "--time-skew" and _i + 1 < len(sys.argv):
        TIME_SKEW = int(sys.argv[_i + 1])
GCM_ECHO = "--gcm-echo" in sys.argv
# 🔴 2026-12-05 观测面发现：旧 `--gcm-echo` 对**所有**上行 msgId 原样回「空体」同 ID 帧。
# 其中 9132 `CSProtoWorldPoint`（同场景传送）被客户端连发 **2406 次**（gate_k170_account2.jsonl：
# 9132 IN 2406 / OUT 2406），每次拿到的是空体应答 → 客户端按默认点反复传送（落水）。
# 现语义改为：`--gcm-echo` 只回**运输层空体应答**（503 ping / 504 recycle），其余不回；
# 需要旧的全量 echo 时显式写 `--gcm-echo-all`（实验用，日志会标 echo=all）。
GCM_ECHO_ALL = "--gcm-echo-all" in sys.argv
ECHO_CORE = {503, 504}
# --mask-reply <ids|all>：对指定 msgId 回**同 msgId 空体应答**（seq/头尾沿用请求的 plain[7:25]）。
# 依据（2026-12-09 静态全链 · F-推理现场/2026-12-09_netmanager-conn-constants/ §十）：
#   NetManager.SendMessage(..., isMask=true) 是默认 → NetMsgMaskPlugin.ShowNetMask_msg 把 (msgId,seq)
#   记入 m_MsgMaskCache 并把 m_MaskTimer 重置为 MaskTimeLimit(ctor 默认 10 s)；每帧递减到 0 →
#   ClearMsgMaskCache() + IChannel.Disconnect(isBreak=true) ⇒ 客户端发 FIN 重连（= 观测到的 10 s 环）。
#   k217_mask_candidates.py 统计出的 NO_REPLY 集合 = 客户端发来但我们从未回 ⇒ 遮罩永不清。
# all = 9100,10784,10807,11073,5900,9596（2026-12-09 gate_c9a+c9b 实测清单）。
MASK_REPLY_ALL = (9100, 10784, 10807, 11073, 5900, 9596)
MASK_REPLY = set()
for _i, _a in enumerate(sys.argv):
    if _a == "--mask-reply" and _i + 1 < len(sys.argv):
        _v = sys.argv[_i + 1]
        if _v == "all":
            MASK_REPLY = set(MASK_REPLY_ALL)
        else:
            MASK_REPLY = {int(x) for x in _v.split(",") if x.strip()}
# --contract-reply / --no-contract-reply（2026-12-10）：按 proto 契约回「合法应答」——
#   判据来源 = msgcat（LurukaPS coverage 的 rsp 字段）+ replies.py（真体按 proto 字段号构造）：
#     · rsp == ProtoNullRsp            → 同 msgId 空体（这就是契约，不是偷懒）
#     · REAL 表里的 id（9105/10784/5900/6073/18030/18032/18048/9953/9134/9133/9137/10786/10807）
#                                      → 构造好的真体
#     · 台账未登记 rsp 的 id            → 空体（客户端按 isMask 发出，要清遮罩）
#   开它时 `--mask-reply` 的补发分支让位（同一件事，不重复发两帧）。
#   依据：`k222` 全量对照（一次场景会话 22 个 msgId，只有 2 个拿到语义应答）。
CONTRACT_REPLY = "--no-contract-reply" not in sys.argv
# --worldmap：收到客户端 9100 CSEnterWorldMap 后，推 9103 CSProtoWorldMapSync（体=WorldMapNotify）。
# 依据：coverage.json 9100 rsp=ProtoNullRsp（空体，现有 echo 已合法）；真正进场景靠服务端主动推 9103
# （LurukaPS `src/handlers/world.js:385` on('EnterWorldMap') → worldSync → push CSProtoWorldMapSync + return {}）。
# 体从 run/worldmap_notify.hex 热读（改文件即换体，不必重启 gate——换 gate 体等于踢客户端，见判例）。
WORLDMAP = "--worldmap" in sys.argv
# 缺省体路径 = 共享死名（会被并行的其它会话覆盖，判例 2026-12-04_gate-body-dead-filename-overwritten）。
WORLDMAP_FILE = os.path.join(RUN_DIR, "worldmap_notify.hex")
# --wm-body-file <path>：9103 的体改从该文件热读（todo #114）。每轮用带 tag 的独立文件名，
# 不再落共享名——否则「推出去的体不是本轮生成的那份」会让整轮判据作废（2026-12-04 701 轮已发生）。
# 推帧日志同时记两个校验值：body_sha256（二进制体）与 src_file_sha256（文件原始字节，与 file-hash 同口径），
# 判据 = 日志 src_file_sha256 与该轮生成文件的 file-hash 一致。
WM_BODY_FILE = None
for _i, _a in enumerate(sys.argv):
    if _a == "--wm-body-file" and _i + 1 < len(sys.argv):
        WM_BODY_FILE = os.path.abspath(sys.argv[_i + 1])
# --wm-nobattle：只推 9103，不推战斗同步（默认推 10006）。
# --wm-objbattle：额外推 10009 SCObjBattleInfoSync。默认**不推**——理由（本轮实测）：
#   客户端 10009 的消费方是 Lua（`ui/auxiliary/serverListener.socket_10009` →
#   `battleStore.rsp_syncObjBattleInfo`），它要求 `infos` 非 nil；空体解出的 `infos` 为 nil
#   → `battleAction.lua:137: bad iteration (table expected, got nil)`。要发就得带真 infos
#   （= PlayerData.heros_info.battle_infos 非空），当前 data 为空 → 发不了。
# --wm-every：每个连接都推 9103（默认只推一次/进程）。默认单次的依据：进场景只需一次；
#   每周期（60 s）重推会二次 CutWorld（本轮实测每周期都重跑 EnterSceneInternal）。
WM_BATTLE = "--wm-nobattle" not in sys.argv
WM_OBJBATTLE = "--wm-objbattle" in sys.argv
WM_EVERY = "--wm-every" in sys.argv
WM_SENT = [0]
# --scene-mode <N>：9103 之后立即推 11055 CSProtoSceneModeChange{mode}（默认关，不改既有行为）。
# 依据：① CSProtoSceneModeChange=11055（dump.cs 2154014）；
#   ② Protocal.Cs.SceneModeChange 体 `[ProtoMember(1, Name="mode")] public int mode`（dump.cs 2287087）；
#   ③ 参考实现 worldSync 在 9103 之后紧跟 pushSceneMode（LurukaPS scene-mode.js:85；未解析到行则不发）。
# 真机基线：9103 后每秒 `sceneMode不存在id为0的配置, 场景id=700, proxyType=Home`（117 条/轮）。
# 判据：① gate `scenemode_sent` 回执；② invoke AzurWorld.get_OnlineMode（RVA 0x6315340，静态无参）
#   由 0 变 N ⇒ 11055 被消费；③ 客户端日志行 id 由 0 变 N（链路通、值不在表）或整行消失（N 在表内）。
SCENE_MODE = None
for _i, _a in enumerate(sys.argv):
    if _a == "--scene-mode" and _i + 1 < len(sys.argv):
        SCENE_MODE = int(sys.argv[_i + 1])
# --data-file <path>：SCEnterGame 字段 1（PlayerData）体热读（hex 一行，含 `0a <len>` 包装）。
# 为什么需要：编队数据（PlayerData.group_mgrs，字段 20）只能由服务端下发；内建默认 `0a 02 1a 00`
# 只给空 heros_info，客户端 LoadPlayerTask 取不到主控实体 → `playerManager.lua:131` index nil。
# 体生成器：run/mk_sc_enter_data.py（字段号实读 dump.cs:2220831/2202172/2210671/2210570/2210513）。
# 日志记 data_sha256：与生成物对账，防「推的不是我生成的那份」（2026-12-05 共享文件事故同形）。
DATA_FILE = None
for _i, _a in enumerate(sys.argv):
    if _a == "--data-file" and _i + 1 < len(sys.argv):
        DATA_FILE = os.path.abspath(sys.argv[_i + 1])
# --wm-mode-file：从 run/scene_mode.txt 热读 mode（每连接读一次）——一轮里换 mode 不必重启 gate。
# #118 收敛：这是 k155 副本（gate_k155.py::load_scene_mode）的做法，并入主文件；只在显式给旗标时启用，
# 不改既有默认行为（不给旗标时仍只有 --wm-mode-seq / --scene-mode 会发 11055）。
WM_MODE_FILE = "--wm-mode-file" in sys.argv
# --task-sync [taskId]：收到客户端 9853 CSProtoTaskSync 后，应答 SCTaskSync 最小体（默认关）。
# 依据：任务数据唯一来源 = 9853（`TaskStore.SetSyncData(SCTaskSync)` 的 E8 唯一调用点 =
#   `TaskManager.OnSocket_9853`，0x4D2654B → 0x4D26430）；体形状全字段见
#   `ccbp:L3/azupro/D-静态反编译面/14-任务系统与TaskEntity工厂.md` §四十三；
#   生成器/校验器 `run/k198_task_sync.py`（同构编码 + 自解码自检 PASS）。
# 最小体 = SCTaskSync{ tasks=[Task{task_id, nodes=[TaskNode{node_id}]}], trace_list=[task_id], next_main_id=task_id }
# 默认 task=106002（序章「星轨起始之迹」，全库唯一用到 contentType 16600 的任务）。
# 判据：gate `task_sync_sent` + 客户端 `k190` 的 `task_face_exec_len > 0`；空体/缺 tasks 也合法 ⇒ 必须看计数。
TASK_SYNC = "--task-sync" in sys.argv
TASK_SYNC_TASK = 106002
TASK_SYNC_NODE = 63
# 🔴 9853 是**服务端主动下发**（2026-12-05 静态取证）：`CSProtoTaskSync` 在 dump 全库只出现在枚举
#   定义 1 处、无任何引用；gate 历史日志 0 条 9853 上行 ⇒ 客户端从不请求，「收到才回」是死分支。
#   推送时机 = 9100（CSEnterWorldMap）：此时 TaskManager/TaskStore 已创建，且客户端 recovery 正等这份
#   数据（`TaskRecoveryHandler`：StartFullReconnect → ForbidInput(true, reason=0x1b=27 TaskRecovery)；
#   `OnTaskSyncApplied` 才把 m_fullReconnectState 1→2 收尾 → EndRecoveryInput → ForbidInput(false)）。
#   哨兵：每进程推一次（与 WM_SENT 同款）；`--task-sync-every` 可每连接重推。
TASK_SYNC_SENT = [0]
TASK_SYNC_EVERY = "--task-sync-every" in sys.argv
# 触发点（2026-12-05 加）：9100（默认，向后兼容）/ 5001 / both。
# 依据：全量重连每 ~10 s 一次，每次 `TaskRecoveryHandler.BeginFullReconnect` 都会
#   `TaskStore.ClearForFullReconnect()`（E8 调用点 0x4D03006）清空任务表 + ForbidInput(true, 27)；
#   而客户端只在**约一半**连接上重发 9100（`k203_gate_timeline.py` 的 seq9100），
#   5001 则在**每条连接**上都有 ⇒ 要让「每个恢复周期都拿到 sync」，触发点应为 5001。
# 每条连接至多推一次（`st["task_sync_done"]`）：`both` = 5001 优先、9100 兜底。
TASK_SYNC_ON = "9100"
# `--task-sync-values 0[,1,…]`：TaskNode.node_values（字段 1，repeated uint，非 packed）。
# 依据（2026-12-06 03:49 客户端 MJLog）：只发 `node_id` 时客户端报
#   `[TaskExec][Sync] …任务节点内没有任何进度相关的数据… 任务Id:106002,节点Id63,第0个`
#   → `[TaskRecovery] 9853 apply failed`（`SetSyncData` 内 HUD 刷新抛 NRE）⇒ 节点必须带进度值。
# 留空 = 保持旧体（`k199` 与 `k198` 的逐字节对拍仍 PASS）。
TASK_SYNC_VALUES = []
for _i, _a in enumerate(sys.argv):
    if _a == "--task-sync-on" and _i + 1 < len(sys.argv) and sys.argv[_i + 1] in ("9100", "5001", "both", "scene"):
        TASK_SYNC_ON = sys.argv[_i + 1]
for _i, _a in enumerate(sys.argv):
    if _a == "--task-sync" and _i + 1 < len(sys.argv) and sys.argv[_i + 1].isdigit():
        TASK_SYNC_TASK = int(sys.argv[_i + 1])
    if _a == "--task-sync-node" and _i + 1 < len(sys.argv):
        TASK_SYNC_NODE = int(sys.argv[_i + 1])
    if _a == "--task-sync-values" and _i + 1 < len(sys.argv):
        TASK_SYNC_VALUES = [int(_x) for _x in sys.argv[_i + 1].split(",") if _x.strip().isdigit()]
SCENE_MODE_FILE = os.path.join(RUN_DIR, "scene_mode.txt")
# ---- 账号层（2026-12-05 Rushiera 拍板：多账号 + 手动切换 + 测试号）----
# 默认读 run/accounts/index.json 的 active 账号；`--no-account` 强制回到内建默认（A/B 对照用）。
# 账号档是唯一事实源：PlayerData（5001 字段 1）/ 9103 map_id / 11055 mode 都由它派生，
# 命令行（--data-file / --wm-body-file / --scene-mode）仍可覆盖。
# 账号缺失或损坏只出声不静默：stderr + 日志 account_unavailable，行为回落内建默认（= 旧行为）。
NO_ACCOUNT = "--no-account" in sys.argv
ACCOUNT_ID = None
for _i, _a in enumerate(sys.argv):
    if _a == "--account" and _i + 1 < len(sys.argv):
        ACCOUNT_ID = sys.argv[_i + 1]
ACCOUNT = None
if not NO_ACCOUNT:
    try:
        ACCOUNT = acct.load(ACCOUNT_ID)
        if ACCOUNT is None:
            print("WARN|account_unavailable|id=%s|回落内建默认体"
                  % (ACCOUNT_ID or acct.active_id()), file=sys.stderr)
    except Exception as _e:  # noqa: BLE001
        print("WARN|account_layer_fail|%s:%s" % (type(_e).__name__, _e), file=sys.stderr)
        ACCOUNT = None


def load_scene_mode():
    """返回本轮要下发的 scene_mode 行 id；None = 不发 11055。

    优先级：`--wm-mode-file`（文件热读）> 账号 scenario.scene_mode > None（不发）。
    账号兜底让「测试号换场景」只改账号档，不必改命令行。
    """
    if not WM_MODE_FILE:
        if ACCOUNT is not None:
            try:
                return acct.scene_mode(ACCOUNT)
            except Exception as _e:  # noqa: BLE001
                log({"ev": "scene_mode_account_fail", "err": "%s:%s" % (type(_e).__name__, _e)})
        return None
    try:
        with open(SCENE_MODE_FILE, encoding="utf-8") as f:
            s = f.read().strip()
        if s:
            return int(s)
    except Exception:
        return None
    return None
# --wm-five：9103 之前补 9105 CSProtoWorldMapPointSync / 9126 CSProtoWorldMapMarkListSync，之后补
# 9147 CSProtoWorldCheckpointSync —— 即参考实现 worldSync 的全序（9105 → 9126 → 9103 → 11055 → 9147）。
# 体：9105 `u32s`、9126 mark 列表、9147 checkpoint 均留空（当前无世界状态可填）。
# 依据：LurukaPS `src/handlers/world.js` publish() L245/L246/L265/L297（9147 仅 cmd ∈ {ENTER,49}）。
WM_FIVE = "--wm-five" in sys.argv
# --wm-mode-seq <a,b,c>：进入场景后按顺序试 11055 的 mode 值（每 --wm-mode-every 秒换一个，默认 20）。
# 依据：客户端对「表内不存在」的 mode 直接打 `sceneMode不存在id为N的配置, 场景id=<map>`；对有效 id 静默
# ⇒ 用客户端报错当探针。替代「解 MMap 容器读 scene_mode 表」：TDSceneMode 是 struct，行数据只能走
# TDBaseTable<TDataTable,TData,TKey>.GetData（泛型实例方法，不在类的 method 表，agent invoke 取不到）。
WM_MODE_SEQ = []
for _i, _a in enumerate(sys.argv):
    if _a == "--wm-mode-seq" and _i + 1 < len(sys.argv):
        WM_MODE_SEQ = [int(x) for x in sys.argv[_i + 1].split(",") if x.strip()]
WM_MODE_EVERY = 20
for _i, _a in enumerate(sys.argv):
    if _a == "--wm-mode-every" and _i + 1 < len(sys.argv):
        WM_MODE_EVERY = max(3, int(sys.argv[_i + 1]))
# --wm-keep <秒>：进入场景后每 N 秒推一次 10006（空体，C# `BattleParser.OnSocket_10006` 安全）。
# 用途：todo §十五 #113 —— 判「进场景后 64/82 s 客户端自行退出」是否因为「服务端停发」；存活 > 5 min 即否。
WM_KEEP = 0
for _i, _a in enumerate(sys.argv):
    if _a == "--wm-keep" and _i + 1 < len(sys.argv):
        WM_KEEP = max(3, int(sys.argv[_i + 1]))
WM_LIVE = {"tx": None, "conn": None, "tail": None, "mode_i": [0], "n_keep": [0], "n_mode": [0],
           "thread": False, "t0": 0.0}
# --udp-login：UDP 1001（CSProtoLogin）业务应答——回 SCLogin(1001) KCP PUSH（InitializeListener 实读 1001 监听）
UDP_LOGIN = "--udp-login" in sys.argv
TOKEN_FILE = os.path.join(RUN_DIR, "token_body.hex")  # --token-file 时热读（兼容旧实验）

KEY_FILE = os.path.join(RUN_DIR, "obf_key.hex")
try:
    OBF_KEY = bytes.fromhex(open(KEY_FILE, encoding="utf-8").read().strip())
except Exception:
    OBF_KEY = b""

SRV_KEY_FILE = os.path.join(RUN_DIR, "gate_server_x25519.json")
MATERIAL_FILE = os.path.join(RUN_DIR, "gate_material.json")
POKE_FILE = os.path.join(RUN_DIR, "gate_poke.json")


def load_server_handshake():
    """服务端 X25519 密钥对：持久化，重启 pub 不变（客户端重连不能换钥）。"""
    try:
        obj = json.load(open(SRV_KEY_FILE, encoding="utf-8"))
        priv = bytes.fromhex(obj["priv"])
        h = gc.Handshake(priv)
        if h.pub.hex() == obj.get("pub"):
            return h
    except Exception:
        pass
    h = gc.Handshake()
    with open(SRV_KEY_FILE, "w", encoding="utf-8") as f:
        json.dump({"priv": h.priv.hex(), "pub": h.pub.hex(),
                   "created": time.strftime("%Y-%m-%dT%H:%M:%S")}, f)
    return h


SERVER_HS = load_server_handshake()


def log(rec):
    """落一行日志。**协议名自动注入**——日志就是观测面（本机视觉面不可靠，判据要从日志读）。

    注入规则：rec 自己的 msgId + rec.sent[] 里每一项的 msgId；查不到名字就留 None，
    由 `msgcat.py --stat` 的「未命名 id」显式暴露（不猜、不静默）。
    """
    # 连接台账：该连接的所有事件自动带 conn + el_ms，判据（10 s 周期）从日志一次读全
    _cid = getattr(_TLS, "conn", None)
    if _cid is not None:
        rec.setdefault("conn", _cid)
        _a = getattr(_TLS, "accept_ms", None)
        if _a:
            rec.setdefault("el_ms", int(time.time() * 1000) - _a)
    mid = rec.get("msgId")
    if isinstance(mid, int):
        rec.setdefault("name", mc.name(mid))
    for s in rec.get("sent") or ():
        if isinstance(s, dict) and isinstance(s.get("msgId"), int):
            s.setdefault("name", mc.name(s["msgId"]))
    rec["t"] = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime()) + (".%03d" % (int(time.time() * 1000) % 1000))
    with LOCK:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def parse_kcp(b):
    """返回 (前缀长度, conv, cmd, frg, wnd, ts, sn, una, ln, payload) 或 None。"""
    for off in (PREFIX, 0):
        if len(b) < off + HDR:
            continue
        conv, cmd, frg, wnd, ts, sn, una, ln = struct.unpack("<IBBHIIII", b[off:off + HDR])
        if cmd not in (CMD_PUSH, CMD_ACK, CMD_WASK, CMD_WINS):
            continue
        if off + HDR + ln != len(b):
            continue
        return off, conv, cmd, frg, wnd, ts, sn, una, ln, b[off + HDR:]
    return None


def pb_varint(v):
    out = bytearray()
    while True:
        b = v & 0x7F
        v >>= 7
        if v:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def enter_game_callback_body(reconnect=False):
    """SCEnterGameCallbackStart(5011)：字段 1..5（tag 实读，D §11.2）。
    #103 起删掉旧的 7/8 占位（那两字节不是合法字段，靠「被当未知字段忽略」也不算对形状）；
    字段 1 回显请求的 reconnect（参考实现 `reconnect: !!r.reconnect`）。
    判据：客户端 `sceneMode` 前的 EnterGameCallback 照常执行（真机 2026-12-04 k155b 轮）。"""
    now = int(time.time() * 1000)
    b = b"\x08" + bytes([1 if reconnect else 0])  # 1 reconnect（回显）
    b += b"\x10" + pb_varint(10001)    # 2 playerId
    b += b"\x18\x00"                   # 3 crcRandIndex = 0
    b += b"\x20" + pb_varint(now)      # 4 serverTime = now(ms)
    b += b"\x28\x00"                   # 5 timeOffset = 0
    return b


def sc_enter_game_type_body(enter_type=1):
    """5015 SCEnterGameType：字段 1 enter_type（pbmeta 实读，仅此 1 个字段）。
    #103：只在 reconnect 时发，且 enter_type=3 —— 参考实现 game.js:2692-2694（type2 会让客户端丢弃 9853）。"""
    return b"\x08" + pb_varint(enter_type)


def sc_enter_game_body(reconnect=False, ntf_seq=0, req_seq=0, global_zone_id=908,
                       data_head=None):
    """SCEnterGame（5001 的响应）：字段号 pbmeta 实读 1 data(PlayerData) / 2 reconnect / 3 time_zone /
    4 time / 5 time_msec / 6 player_id / 7 server_token / 8 rc4_key / 9 ntf_seq / 10 req_seq /
    11 line_id / 12 server_id / 13 node_id / 14 global_zone_id。
    #103（2026-12-04 真机）补齐 2 reconnect / 9 ntf_seq / 10 req_seq / 14 global_zone_id：
      2 回显请求字段 6；9 = 请求字段 23；10 = 请求帧 seq；14 = 908（参考实现同值）。
    字段 3/4/5 = time_zone / time / time_msec（参照 LurukaPS `src/game.js::loginPackets`
    的 `time_zone:8 / time:unix 秒 / time_msec:毫秒余数`）。它们是 `SCEnterGame.ShouldSerialize{TimeZone,Time,TimeMsec}`
    的唯一置真来源：全 0/0/0 → `TimeUtils.ResetServerTimeForNewSession` + `SyncServerTime` 不执行（D §十六 结论 3/4）。
    字段 1 data = `0A 02 1A 00`（PlayerData{ heros_info(3): PlayerHerosInfo{} }）：
    SkillService.EnterGameHandler 三层解引用 data(+32) → herosInfo(+40) → battleInfos(+40)，
    data 为 null 才整段跳过；给出空 PlayerHerosInfo 后 battleInfos 已是空 List（new 后即就绪）
    → 0 次循环、不 NRE。依据 D §十 · F/2026-12-03_playerdata-structure/（tag=3 引历史 pbmeta，conditional）。
    data_head 仅供 `--ab-data` 阳性对照改 data 前缀（B 组 `0a 00` = 空 PlayerData，已知必 NRE）。"""
    if data_head is None:
        data_head = b"\x0a\x02\x1a\x00"
        # 优先级：`--data-file`（显式对照）> 账号体 > 内建默认 `0a 02 1a 00`
        if ACCOUNT is not None and not DATA_FILE:
            try:
                data_head = acct.build_data(ACCOUNT)
                log({"ev": "account_used", "id": ACCOUNT.get("id"),
                     "player_id": ACCOUNT.get("player_id"), "stage": ACCOUNT.get("stage"),
                     "len": len(data_head),
                     "sha256": hashlib.sha256(data_head).hexdigest()[:16]})
            except Exception as _e:  # noqa: BLE001
                log({"ev": "account_build_fail", "id": ACCOUNT.get("id"),
                     "err": "%s:%s" % (type(_e).__name__, _e)})
                data_head = b"\x0a\x02\x1a\x00"
        # --data-file：热读一份 hex 体（含字段 1 包装），用于下发编队等 PlayerData 内容
        if DATA_FILE:
            try:
                with open(DATA_FILE, encoding="utf-8") as _f:
                    data_head = bytes.fromhex(_f.read().strip())
                log({"ev": "data_file_used", "file": DATA_FILE, "len": len(data_head),
                     "sha256": hashlib.sha256(data_head).hexdigest()[:16]})
            except Exception as _e:
                log({"ev": "data_file_fail", "file": DATA_FILE, "err": str(_e)})
                data_head = b"\x0a\x02\x1a\x00"
    b = data_head                                   # 1 data(PlayerData) = { 3 heros_info: {} }
    b += b"\x10" + bytes([1 if reconnect else 0])   # 2 reconnect（回显请求字段 6；#103）
    b += b"\x18\x08"                               # 3 time_zone = 8（东八区）
    b += b"\x20" + pb_varint(int(time.time()) + TIME_SKEW)     # 4 time = unix 秒（+ --time-skew）
    b += b"\x28" + pb_varint(int(time.time() * 1000) % 1000)  # 5 time_msec = 毫秒余数（0..999）
    _pid = int(ACCOUNT.get("player_id")) if ACCOUNT else 10001
    b += b"\x30" + pb_varint(_pid)                 # 6 player_id（账号层给；默认 10001）
    tok = b"local-token"
    b += b"\x3a" + bytes([len(tok)]) + tok         # 7 server_token
    b += b"\x48" + pb_varint(ntf_seq)              # 9 ntf_seq（回显请求字段 23；#103）
    b += b"\x50" + pb_varint(req_seq)              # 10 req_seq = 请求帧 seq（#103）
    b += b"\x58\x00"                               # 11 line_id = 0（参考实现同值）
    b += b"\x62\x02" + b"jp"                       # 12 server_id = "jp"
    b += b"\x6a\x02" + b"n1"                       # 13 node_id = "n1"
    b += b"\x70" + pb_varint(global_zone_id)       # 14 global_zone_id（#103）
    return b


def parse_tail(tail18):
    """请求/响应帧的 18 B 头尾（plain[7:25]）：error(2) + seq(4) + pushSeq(4) + signature(8)。
    布局出处：LurukaPS `src/wire.js` L44–47（writeUInt16BE(error,7) / seq@9 / pushSeq@13 / sig@17）。"""
    t = bytes(tail18)[:18]
    if len(t) < 18:
        t = t + b"\x00" * (18 - len(t))
    return {"error": int.from_bytes(t[0:2], "big"), "seq": int.from_bytes(t[2:6], "big"),
            "push_seq": int.from_bytes(t[6:10], "big"), "signature": t[10:18].hex()}


def make_tail(t, seq=0, push_seq=0):
    """按 wire.js 布局造 18 B 头尾（error 沿用请求）。"""
    return (struct.pack(">H", t.get("error", 0)) + struct.pack(">I", seq)
            + struct.pack(">I", push_seq) + bytes.fromhex(t.get("signature") or "00" * 8))


def parse_enter_game_fields(body):
    """CSEnterGame 请求字段（dump.cs 2221508）：6 reconnect / 23 ntf_seq / 27 device_grade /
    41 crypto_version / 43 client_public_key。
    🔴 旧 `gc.parse_enter_game` 取 27 当 crypto_version 是误读（27=device_grade，本机恰为 3；
    判例 `…_csenter-game-field27-device-grade_判例.md`）。41 才是 crypto_version。两个都读并各自落日志。"""
    out = {"reconnect": False, "ntf_seq": 0, "crypto_version": None, "device_grade": None,
           "client_public_key": None}
    try:
        for fn, wt, v in gc.pb_walk(bytes(body)):
            if fn == 6 and wt == 0:
                out["reconnect"] = bool(v)
            elif fn == 23 and wt == 0:
                out["ntf_seq"] = v
            elif fn == 27 and wt == 0:
                out["device_grade"] = v
            elif fn == 41 and wt == 0:
                out["crypto_version"] = v
            elif fn == 43 and wt == 2 and len(v) == 32:
                out["client_public_key"] = v
    except Exception:
        pass
    return out


def build_login_frames(req_body, tail18, token_body, tx, data_head=None):
    """5001 应答的帧序列（#103，契约 = LurukaPS `game.js::loginPackets` L2684–2716）：
        5014(握手,未加密) → 5011 → [5015 仅 reconnect, enter_type=3] → 5001(响应,末位)
    seq/pushSeq（wire.js 编码循环 server.js L359–376）：
        token seq=0 push=req.push+1；5011 push=+2；5015 push=+3；
        5001 是响应 → seq=req.seq、pushSeq=当前 ntfSeq（不再自增）。
    返回 (wire_bytes, meta)；meta.sent 给逐帧明文头（供 k155_frames_check 自解校验）。
    🔴 返回值已是拼接好的 bytes——调用点禁止再 `b"".join(...)`（判例 bytes-join-bytes-selftest-gap）。"""
    t = parse_tail(tail18)
    req = parse_enter_game_fields(req_body)
    req.update({"seq": t["seq"], "push_seq": t["push_seq"], "error": t["error"]})
    reconnect = bool(req["reconnect"])
    ntf = t["push_seq"]
    frames = []
    ntf += 1
    frames.append((0x1396, token_body, 0, ntf, False))
    ntf += 1
    frames.append((5011, enter_game_callback_body(reconnect), 0, ntf, True))
    if reconnect:
        ntf += 1
        frames.append((5015, sc_enter_game_type_body(3), 0, ntf, True))
    frames.append((5001,
                   sc_enter_game_body(reconnect=reconnect, ntf_seq=req["ntf_seq"],
                                      req_seq=t["seq"], global_zone_id=908, data_head=data_head),
                   t["seq"], ntf, True))
    parts, sent = [], []
    for mid, body, seq, push, gcm in frames:
        hdr_tail = make_tail(t, seq, push)
        if gcm and tx is not None:
            fr = tx.seal(build_plain_frame(mid, body, hdr_tail))
        else:
            fr = build_tcp_frame(mid, body, hdr_tail)
        parts.append(fr)
        sent.append({"msgId": mid, "seq": seq, "pushSeq": push, "len": len(fr),
                     "body_len": len(body), "body": body.hex()[:400]})
    return b"".join(parts), {"req": req, "order": [x[0] for x in frames], "sent": sent}


def sc_login_body():
    """SCLogin（1001 响应）：字段类型经运行时 `fields` 实读（2026-12-03 23:00 轮）：
    1 open_id: System.String · 2 pid: System.Nullable<System.UInt32> ·
    3 server_token: System.String · 4 guid: System.Nullable<System.UInt32> ·
    5 sign: System.Nullable<System.UInt64>。
    tag 取 pbmeta 顺序索引 1..5 —— 同机制在 SCEnterGameToken 上已被客户端接受（5014 守卫字节 1/1/1 实锤）。
    取值沿用 SDK 登录面已验值（LOGIN_UID=10001 / LOGIN_TOKEN=local-token）；sign 补 0（不省略）。"""
    b = b"\x0a\x05" + b"10001"          # 1 open_id (string)
    b += b"\x10" + pb_varint(10001)     # 2 pid (uint32)
    b += b"\x1a\x0b" + b"local-token"   # 3 server_token (string)
    b += b"\x20" + pb_varint(10001)     # 4 guid (uint32)
    b += b"\x28" + pb_varint(0)         # 5 sign (uint64)
    return b


def load_token_body():
    """5014 体：默认动态生成（真 serverPub）；--token-file 时从文件热读（旧实验兼容）。"""
    if "--token-file" in sys.argv:
        try:
            with open(TOKEN_FILE, encoding="utf-8") as f:
                return bytes.fromhex(f.read().strip())
        except Exception:
            pass
    return gc.build_token_body(SERVER_HS.pub)


def load_worldmap_body():
    """9103 WorldMapNotify 体 + 来源校验信息（todo #114）。

    路径：`--wm-body-file <path>` 显式给则用它；不给则用老的共享名 run/worldmap_notify.hex
    （共享名会被并行会话覆盖 → 判例 2026-12-04_gate-body-dead-filename-overwritten）。
    返回 (body, src)：src = path / ok / file_sha256（**文件原始字节**，与 `file-hash` 同口径）/
    size / mtime；读失败时 ok=False + err、body 为空（= 不推 9103）。
    日志里的 body_sha256 另对**二进制体**算——两者合起来才能证明「推出去的就是本轮算的那份」。

    字段号出处 proto/lua/proto/WorldMap.proto:428：1 cmd / 2 creator_id / 3 map_id /
    4 notify_id / 5 player_id / 6 map_info(WorldMap) / 9 chats / 10 zone_id /
    11 client_trans_data / 13 area_id / 14 area_line / 15 extra_data / 16 boss_refresh_infos。
    cmd 取值 WorldMapCmdType：WMCT_ENTER=256（dump.cs 2291245）/ WMCT_RELOAD_WORLD_FLOW=49。"""
    # 账号层：未显式给 --wm-body-file 时，按账号 scenario 现生成（测试号换地图只改账号档）。
    # src.kind="account" 与文件分支的 "file" 必须分开——否则「体哈希」会被当成「文件哈希」
    # （判例 2026-12-05_two-hash-scopes-in-ledger）。
    if not WM_BODY_FILE and ACCOUNT is not None:
        try:
            body = acct.build_wm_body(ACCOUNT)
            return body, {"kind": "account",
                          "path": "<account:%s:scenario>" % ACCOUNT.get("id"),
                          "map_id": (ACCOUNT.get("scenario") or {}).get("map_id"),
                          "ok": True, "file_sha256": hashlib.sha256(body).hexdigest(),
                          "size": len(body), "mtime": "account"}
        except Exception as _e:  # noqa: BLE001
            log({"ev": "wm_body_account_fail", "err": "%s:%s" % (type(_e).__name__, _e)})
    path = WM_BODY_FILE or WORLDMAP_FILE
    try:
        with open(path, "rb") as f:
            raw = f.read()
        body = bytes.fromhex(raw.decode("utf-8").strip())
        return body, {"kind": "file", "path": path, "ok": True,
                      "file_sha256": hashlib.sha256(raw).hexdigest(), "size": len(raw),
                      "mtime": time.strftime("%Y-%m-%d %H:%M:%S",
                                             time.localtime(os.path.getmtime(path)))}
    except Exception as e:
        return b"", {"kind": "file", "path": path, "ok": False,
                     "err": "%s: %s" % (type(e).__name__, e)}


def send_scene_mode(conn, tx, tail, mode):
    """发 11055 CSProtoSceneModeChange{mode}（体 = tag1 varint）；返回是否发出。

    字段出处：`Protocal.Cs.SceneModeChange` `[ProtoMember(1, Name="mode")] public int mode`（dump.cs 2287087）。
    调用点：参考实现 worldSync 在 9103 之后紧跟 pushSceneMode（LurukaPS scene-mode.js:85 → 本函数对应 11055）。
    """
    try:
        mb = b"\x08" + pb_varint(int(mode))  # tag1 varint mode
        fr = tx.seal(build_plain_frame(11055, mb, tail))
        with LOCK:
            conn.sendall(fr)
        log({"ev": "scenemode_sent", "msgId": 11055, "mode": int(mode), "len": len(fr), "body": mb.hex()})
        return True
    except OSError as e:
        log({"ev": "scenemode_fail", "mode": int(mode), "err": str(e)})
        return False


def do_transport(conn, st, plain, peer):
    """9132 CSWorldMapPointTransport{point_id} → 真传送：改账号 spawn 后重推 9103 + 11055 + 9105。

    为什么必须做：`coverage` 里 9132 的 rsp 只是 ProtoNullRsp（=「收到」），**位置由服务端决定**；
    只回空体 = 客户端以为传送成功但人在原地（她现场反馈的「点不动 / 地方进不去」之一）。
    坐标来源 = `tables/Tables/world_borthpos.json` 的 `borthPoint`（cm），与 9100 出生点同口径。
    判据：日志 `transport_applied{point_id,map_id,spawn}` + `worldmap_sent{why:transport}` 的
    `body_sha256`（= 用新 spawn 重建的那份体）。
    """
    pid = rp.first_field(plain[25:], 1)
    if not pid:
        log({"ev": "transport_skip", "peer": peer, "why": "no point_id"})
        return False
    pos, city = rp.point_pos(pid)
    if not pos:
        log({"ev": "transport_unknown_point", "peer": peer, "point_id": pid,
             "why": "world_borthpos 无该 id / borthPoint 不可解析"})
        return False
    if ACCOUNT is None:
        log({"ev": "transport_skip", "peer": peer, "point_id": pid, "why": "no account"})
        return False
    sc = ACCOUNT.setdefault("scenario", {})
    prev = sc.get("spawn")
    sc["spawn"] = pos
    if city:
        sc["map_id"] = int(city)
    log({"ev": "transport_applied", "peer": peer, "point_id": pid, "map_id": sc.get("map_id"),
         "area_id": sc.get("area_id"), "spawn": pos, "prev_spawn": prev})
    wb, src = load_worldmap_body()
    if not wb:
        log({"ev": "transport_wm_empty", "peer": peer, "src": src})
        return True
    try:
        fr = st["tx"].seal(build_plain_frame(9103, wb, plain[7:25]))
        conn.sendall(fr)
        log({"ev": "worldmap_sent", "peer": peer, "msgId": 9103, "len": len(fr), "why": "transport",
             "point_id": pid, "body_sha256": hashlib.sha256(wb).hexdigest(), "src": src})
    except OSError as e:
        log({"ev": "worldmap_fail", "peer": peer, "err": str(e), "why": "transport"})
        return True
    mode = acct.scene_mode(ACCOUNT) if ACCOUNT is not None else None
    if mode is not None:
        send_scene_mode(conn, st["tx"], plain[7:25], mode)
    pts_body, _k = rp.b_9105(b"")
    try:
        fr = st["tx"].seal(build_plain_frame(9105, pts_body, plain[7:25]))
        conn.sendall(fr)
        log({"ev": "wm_pre_sent", "peer": peer, "msgId": 9105, "len": len(fr),
             "body_len": len(pts_body), "why": "transport"})
    except OSError as e:
        log({"ev": "wm_pre_fail", "peer": peer, "msgId": 9105, "err": str(e)})
    return True


def wm_live_loop():
    """进入场景后的保活 + mode 探针（daemon）。

    两条判据都取客户端可读的东西：
      ① 11055 是否被接受：客户端日志 `sceneMode不存在id为0的配置, 场景id=<map>` 消失（mode 在表内）
         或变成 `id为N`（N 不在表内）—— 客户端自己就是探针，不必解 MMap 容器读 scene_mode 表。
      ② 存活：本线程启动后客户端仍能被 18781 读到 / gate 仍在收，超过 5 min 即
         「#113 的 64 s / 82 s 退出与『服务端停发』无关」。
    """
    last_keep = 0.0
    last_mode = 0.0
    while True:
        time.sleep(0.5)
        tx, conn, tail = WM_LIVE["tx"], WM_LIVE["conn"], WM_LIVE["tail"]
        if tx is None or conn is None:
            continue
        now = time.time()
        if WM_KEEP and now - last_keep >= WM_KEEP:
            last_keep = now
            try:
                fr = tx.seal(build_plain_frame(10006, b"", tail))
                with LOCK:
                    conn.sendall(fr)
                WM_LIVE["n_keep"][0] += 1
                log({"ev": "wm_keep_sent", "msgId": 10006, "n": WM_LIVE["n_keep"][0],
                     "uptime_s": round(now - WM_LIVE["t0"], 1), "len": len(fr)})
            except OSError as e:
                log({"ev": "wm_keep_fail", "err": str(e), "uptime_s": round(now - WM_LIVE["t0"], 1)})
                WM_LIVE["tx"] = None
                continue
        if WM_MODE_SEQ and now - last_mode >= WM_MODE_EVERY:
            last_mode = now
            i = WM_LIVE["mode_i"][0]
            if i < len(WM_MODE_SEQ):
                ok = send_scene_mode(conn, tx, tail, WM_MODE_SEQ[i])
                WM_LIVE["mode_i"][0] = i + 1
                WM_LIVE["n_mode"][0] += 1
                log({"ev": "wm_mode_probe", "mode": WM_MODE_SEQ[i], "ok": ok, "idx": i + 1,
                     "of": len(WM_MODE_SEQ), "uptime_s": round(now - WM_LIVE["t0"], 1)})


SIG_PAD = 18  # 头部 = 4(len)+1(flag)+2(msgId)+18 = 25 = Translator.HeaderLength（运行时 statics 实读）


def obfuscate(buf):
    """Translator.Obfuscate：buf[7:] 逐字节 XOR key[(i + len/3 - 7) % keyLen]（原地）。"""
    n = len(buf)
    if not OBF_KEY or n <= 7:
        return buf
    v35 = n // 3 - 7
    k = len(OBF_KEY)
    for i in range(7, n):
        buf[i] ^= OBF_KEY[(i + v35) % k]
    return buf


def deobfuscate(buf):
    b = bytearray(buf)
    return bytes(obfuscate(b))


def build_tcp_frame(msg_id, body=b"", tail=None):
    """TCP 明文帧：[u32 BE packetLength][1B flag][u16 BE msgId][18B 头尾][body]，整帧混淆（从 offset 7）。"""
    if tail is None or len(tail) != SIG_PAD:
        tail = b"\x00" * SIG_PAD
    inner = struct.pack(">BH", 0, msg_id) + tail + body
    ln = 4 + len(inner)
    if ln < 25:
        inner += b"\x00" * (25 - ln)
    pkt = bytearray(struct.pack(">I", 4 + len(inner)) + inner)
    return bytes(obfuscate(pkt))


def build_plain_frame(msg_id, body=b"", tail=None):
    """未混淆的明文帧（供 GCM Seal 用；头部 25 B）。"""
    if tail is None or len(tail) != SIG_PAD:
        tail = b"\x00" * SIG_PAD
    inner = struct.pack(">BH", 0, msg_id) + tail + body
    ln = 4 + len(inner)
    if ln < 25:
        inner += b"\x00" * (25 - ln)
    return bytes(struct.pack(">I", 4 + len(inner)) + inner)


# ---- 9853 SCTaskSync 体（纯 stdlib protobuf wire；与 run/k198_task_sync.py 同构）----
def _pb_varint(n):
    n = int(n)
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        out.append(b | 0x80 if n else b)
        if not n:
            return bytes(out)


def _pb_u32(field, value):
    return _pb_varint((field << 3) | 0) + _pb_varint(int(value) & 0xFFFFFFFF)


def _pb_bytes(field, payload):
    return _pb_varint((field << 3) | 2) + _pb_varint(len(payload)) + payload


def build_task_sync_body(task_id, node_id, values=None):
    """SCTaskSync{ tasks=[Task{task_id, nodes=[TaskNode{node_values, node_id}]}], trace_list=[id], next_main_id=id }。

    字段号依据 Protocal.Cs（dump）：SCTaskSync 1 tasks / 8 trace_list / 10 next_main_id；
    Task 1 task_id / 2 nodes；TaskNode **1 node_values**（repeated uint，非 packed）/ 2 node_id。
    `values` 为空 ⇒ 只发 node_id（旧体，`k199` 对拍基准）；非空 ⇒ 每个值一条字段 1 varint。
    """
    node = b""
    for v in (values or []):
        node += _pb_u32(1, v)
    node += _pb_u32(2, node_id)
    task = _pb_u32(1, task_id) + _pb_bytes(2, node)
    return _pb_bytes(1, task) + _pb_u32(8, task_id) + _pb_u32(10, task_id)


def push_task_sync(conn, tx, tail, why, peer=None, st=None):
    """推一条 9853 `SCTaskSync`（最小体）。返回 True 表示已发出。

    去重/计时交给调用点：`TASK_SYNC_EVERY`（每连接重推）+ `TASK_SYNC_SENT`（每进程一次哨兵）
    + `st["task_sync_done"]`（每条连接至多一次，`--task-sync-on both` 用）。
    记账字段固定：`why`（push@5001 / push@9100）· `n_sent` · `len` · `body_len` · `body_sha256`；
    失败出声 `task_sync_fail`（不静默吞）。
    """
    if tx is None:
        return False
    TASK_SYNC_SENT[0] += 1
    tb = build_task_sync_body(TASK_SYNC_TASK, TASK_SYNC_NODE, TASK_SYNC_VALUES)
    try:
        fr = tx.seal(build_plain_frame(9853, tb, tail))
        conn.sendall(fr)
        log({"ev": "task_sync_sent", "peer": peer, "msgId": 9853, "why": why,
             "n_sent": TASK_SYNC_SENT[0], "len": len(fr), "body_len": len(tb),
             "body_sha256": hashlib.sha256(tb).hexdigest(),
             "task": TASK_SYNC_TASK, "node": TASK_SYNC_NODE, "values": TASK_SYNC_VALUES})
        if st is not None:
            st["task_sync_done"] = True
        return True
    except OSError as e:
        log({"ev": "task_sync_fail", "peer": peer, "err": str(e), "why": why})
        return False


def persist_material(client_pub, material, crypto_version):
    """material 落盘（本地离线服自造会话密钥，仅取证用；报告只写位置与指纹）。"""
    import hashlib
    rec = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "server_pub": SERVER_HS.pub.hex(),
        "client_pub": client_pub.hex(),
        "crypto_version": crypto_version,
        "material": material.hex(),
        "material_sha256": hashlib.sha256(material).hexdigest(),
        "c2s": material[0:20].hex(),
        "s2c": material[20:40].hex(),
    }
    with LOCK:
        with open(MATERIAL_FILE, "w", encoding="utf-8") as f:
            json.dump(rec, f, ensure_ascii=False, indent=1)
    return rec["material_sha256"]


def _pb_varint_out(n):
    """protobuf varint 编码（无符号）。"""
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def _pb_scan(buf):
    """极简 protobuf 扫描 → [(field, wire, value)]。不认识的 wire 直接停（不猜）。"""
    i, out = 0, []
    while i < len(buf):
        key = 0
        shift = 0
        while i < len(buf):
            b = buf[i]
            i += 1
            key |= (b & 0x7F) << shift
            if not (b & 0x80):
                break
            shift += 7
        f, w = key >> 3, key & 7
        if w == 0:
            v, shift = 0, 0
            while i < len(buf):
                b = buf[i]
                i += 1
                v |= (b & 0x7F) << shift
                if not (b & 0x80):
                    break
                shift += 7
        elif w == 1:
            v = int.from_bytes(buf[i:i + 8], "little"); i += 8
        elif w == 2:
            ln = 0
            shift = 0
            while i < len(buf):
                b = buf[i]
                i += 1
                ln |= (b & 0x7F) << shift
                if not (b & 0x80):
                    break
                shift += 7
            v = buf[i:i + ln]; i += ln
        elif w == 5:
            v = int.from_bytes(buf[i:i + 4], "little"); i += 4
        else:
            break
        out.append((f, w, v))
    return out


def ping_body(req_body):
    """SCPing（503 应答）：time_zone · time(定长32) · time_msec(定长32) · **client_ts 回显**。

    为什么必须回 client_ts（反推依据，静态已定）：
      `MainHeartPlugin.CalPing`（reports/pingobs2）算的是
      `DateTimeOffset.Now.ToUnixTimeMilliseconds() - SCPing.get_clientTs()`
      —— `sub_18BE7D270` = `DateTimeOffset.ToUnixTimeMilliseconds`、`sub_186E17440` = `SCPing.get_clientTs`；
      `RefreshHeartStream` 同式再算一次。结果 >0 才进 `MainHeartPingCache.Add`。
      ⇒ 回空体时 clientTs=0 ⇒ ping 恒 ≈ 1.78e12 → UI 顶到 **999 ms**（本轮实测症状）。
      协议形状：`proto/lua/proto/CSCore.proto` 的 CSPing{ping=4, client_ts=7} / SCPing{time_zone=1, time(定长32)=2, time_msec(定长32)=3, client_ts=4}。
      `time_msec` 惯例（社区实现 LurukaPS `game.js:1040`）= 毫秒秒内余数，不是 epoch 毫秒。
    """
    client_ts = 0
    for f, _w, v in _pb_scan(req_body):
        if f == 7 and isinstance(v, int):
            client_ts = v
    now = time.time()
    sec = int(now) & 0xFFFFFFFF
    msec = int(round((now - int(now)) * 1000)) & 0xFFFFFFFF
    body = bytearray()
    body += b"\x08" + _pb_varint_out(9)          # time_zone = 9（JST）
    body += b"\x15" + sec.to_bytes(4, "little")   # time = unix 秒（fixed32）
    body += b"\x1d" + msec.to_bytes(4, "little")  # time_msec = 秒内毫秒（fixed32）
    if client_ts:
        body += b"\x20" + _pb_varint_out(client_ts)  # client_ts 原文回显（uint64）
    return bytes(body)


def handle_tcp_data(conn, d, st):
    """单个 TCP 连接的数据处理：GCM 帧解密 / 明文帧解析 + 5014 应答。"""
    peer = st["peer"]
    if len(d) < 25:
        log({"ev": "tcp_short", "peer": peer, "len": len(d), "hex": d.hex()})
        return
    flag = d[4]
    if flag & 4:
        # ---- GCM 帧：不经过 Translator XOR（UnPackHeader: flag&4 → GCM 解密分支） ----
        if st["rx"] is None:
            log({"ev": "gcm_no_key", "peer": peer, "len": len(d), "hex": d[:96].hex()})
            return
        try:
            plain = st["rx"].open(d)
        except Exception as e:
            log({"ev": "gcm_open_fail", "peer": peer, "len": len(d),
                 "counter": int.from_bytes(d[25:33], "big"), "err": "%s: %s" % (type(e).__name__, e),
                 "hex": d[:96].hex()})
            return
        ln = int.from_bytes(plain[0:4], "big")
        mid = int.from_bytes(plain[5:7], "big")
        body = plain[25:]
        log({"ev": "gcm_open_ok", "peer": peer, "frame_len": len(d), "plain_len": ln,
             "counter": int.from_bytes(d[25:33], "big"), "msgId": mid,
             "body_len": len(body), "body": body.hex()[:800],
             "tail": plain[7:25].hex()})
        # 回一个同 msgId 的加密帧（可构造判据；--gcm-echo 显式开启）
        # 🔴 9100 例外：9100 的应答是 ProtoNullRsp（空体），进场景靠服务端主动推 9103
        # （SceneService.Create 注册 9103 → OnSyncWorldMapData；见 reports/wm3）。开 --worldmap 时
        # 不再对 9100 做同 ID echo——回 echo 是错形状，客户端白等 60 s 回登录页。
        echo_ok = (GCM_ECHO_ALL or (GCM_ECHO and (mid in ECHO_CORE or mc.is_null_rsp(mid)))) and not (TASK_SYNC and mid == 9853)
        if echo_ok and st["tx"] is not None and not (WORLDMAP and mid == 9100):
            if mid == 0x1396:
                ans_body = load_token_body()
            elif mid == 0x1393:
                ans_body = enter_game_callback_body()
            elif mid == 503:
                # SCPing：必须回 client_ts，否则客户端 ping 恒为天文数字（UI 999 ms）
                ans_body = ping_body(plain[25:])
            else:
                ans_body = b""
            ans = st["tx"].seal(build_plain_frame(mid, ans_body, plain[7:25]))
            try:
                conn.sendall(ans)
                log({"ev": "gcm_sent", "peer": peer, "msgId": mid, "len": len(ans),
                     "counter": int.from_bytes(ans[25:33], "big")})
            except OSError as e:
                log({"ev": "gcm_send_fail", "peer": peer, "err": str(e)})
        # --mask-reply：独立补发「同 msgId 空体应答」，不受 --gcm-echo / --worldmap 的 9100 排除约束。
        # 判据：起闸日志回显 mask_reply 集合；日志出现 mask_reply_sent；下一轮 k211 的 dur 应从 10 s 变长。
        if (not CONTRACT_REPLY and mid in MASK_REPLY and not echo_ok and st["tx"] is not None
                and not (TASK_SYNC and mid == 9853)):
            ans = st["tx"].seal(build_plain_frame(mid, b"", plain[7:25]))
            try:
                conn.sendall(ans)
                log({"ev": "mask_reply_sent", "peer": peer, "msgId": mid,
                     "seq": int.from_bytes(plain[9:13], "big"), "tail": plain[7:25].hex(),
                     "body_len": 0, "len": len(ans), "counter": int.from_bytes(ans[25:33], "big")})
            except OSError as e:
                log({"ev": "mask_reply_fail", "peer": peer, "msgId": mid, "err": str(e)})
        # ---- 契约应答层（--contract-reply 默认开，2026-12-10）----
        # 判据来源：msgcat（coverage rsp 字段）+ replies.py（真体按 proto 字段号）。见文件头。
        if (CONTRACT_REPLY and st["tx"] is not None and not echo_ok
                and not (TASK_SYNC and mid == 9853)):
            _handled, _cbody, _ckind = rp.build(mid, plain[25:])
            if _handled:
                ans = st["tx"].seal(build_plain_frame(mid, _cbody, plain[7:25]))
                try:
                    conn.sendall(ans)
                    log({"ev": "contract_reply_sent", "peer": peer, "msgId": mid, "kind": _ckind,
                         "body_len": len(_cbody), "seq": int.from_bytes(plain[9:13], "big"),
                         "len": len(ans), "counter": int.from_bytes(ans[25:33], "big")})
                except OSError as e:
                    log({"ev": "contract_reply_fail", "peer": peer, "msgId": mid,
                         "err": str(e), "kind": _ckind})
            if mid == 9132 and WORLDMAP:
                do_transport(conn, st, plain, peer)
        # --worldmap：9100 CSEnterWorldMap → 推 9103 CSProtoWorldMapSync（WorldMapNotify，体热读）
        # + 战斗同步：默认只发 10006（C# `BattleParser.OnSocket_10006`，空体安全）；
        #   10009 需 `--wm-objbattle`（消费方在 Lua，空体必报 battleAction.lua:137，见上方 flag 注释）
        # 依据（三段，均实读）：① `SceneService.Create` 里 `Register(9103, OnSyncWorldMapData)`
        #   与 `Register(9104, …)`（reports/wm3/pseudo/SceneService__Create.c，同 MethodInfo 槽 qword_19106AB88）
        # ② `OnSyncWorldMapData` 只在 `cmd == 49 || cmd == 256` 进 EnterSceneInternal，末句置 inScene=true
        # ③ LurukaPS `src/handlers/world.js:385` EnterWorldMap → worldSync(推 9103) + syncBattle → return {}
        # --task-sync：9853 SCTaskSync **主动推**（客户端从不发 CSProtoTaskSync ⇒「收到才回」是死分支）。
        # 时机 = 9100（CSEnterWorldMap）处理前先推：TaskStore 已就绪即可消费；与 worldmap 的
        # 「一次/进程」skip 逻辑解耦（worldmap_skip 会 return，若把推送放在其后会被跳过）。
        if (TASK_SYNC and mid == 9100 and st["tx"] is not None
                and not st.get("task_sync_done") and TASK_SYNC_ON in ("9100", "both")
                and (TASK_SYNC_EVERY or not TASK_SYNC_SENT[0])):
            push_task_sync(conn, st["tx"], plain[7:25], "push@9100", peer, st)
        if WORLDMAP and mid == 9100 and st["tx"] is not None:
            wb, wb_src = load_worldmap_body()
            # 场景内保活 / mode 探针都绑「最近一次有效连接」：60 s 重连后旧连接已关，
            # 必须在 skip 判定之前更新，否则后台线程还在往死连接发（OSError 刷日志）。
            if not WM_LIVE["t0"]:
                WM_LIVE["t0"] = time.time()
            WM_LIVE.update({"tx": st["tx"], "conn": conn, "tail": plain[7:25]})
            if (WM_KEEP or WM_MODE_SEQ) and not WM_LIVE["thread"]:
                WM_LIVE["thread"] = True
                threading.Thread(target=wm_live_loop, daemon=True).start()
                log({"ev": "wm_live_start", "keep": WM_KEEP, "mode_seq": WM_MODE_SEQ,
                     "mode_every": WM_MODE_EVERY, "five": WM_FIVE})
            if WM_SENT[0] and not WM_EVERY:
                log({"ev": "worldmap_skip", "peer": peer, "n_sent": WM_SENT[0],
                     "why": "只推一次/进程（--wm-every 可每连接重推）", "src": wb_src})
                # 修（2026-12-10 实测）：worldmap skip 的 return 曾把「场景 9853 推送」一并吞掉——
                # 重连后 TaskStore.ClearForFullReconnect 已清空任务表，conn2/conn3 因此一次 9853 都没收到
                # （证据：gate_s2 两处 worldmap_skip = conn2/conn3，task_sync_sent 仅 conn1 一条）。
                # 判据：skip 连接也必须出现 task_sync_sent（why=push@scene-skip）。
                if (TASK_SYNC and TASK_SYNC_ON in ("scene", "both") and st["tx"] is not None
                        and not st.get("task_sync_scene_done")
                        and (TASK_SYNC_EVERY or not TASK_SYNC_SENT[0])):
                    if push_task_sync(conn, st["tx"], plain[7:25], "push@scene-skip", peer, st):
                        st["task_sync_scene_done"] = True
                return
            if wb:
                # 五帧全序（参考实现 worldSync publish()）：9105 → 9126 → 9103 → 11055 → 9147。
                # 9105/9126 体留空（当前无世界状态）；若客户端对空体报 Lua nil，按 10009 的方式记判例再降级。
                if WM_FIVE:
                    # 9105 体 = 真实「已解锁世界点」列表（replies.b_9105）；9126（地图标记）暂无数据，空体。
                    # 依据：proto CSRepeatedUint32{u32s}；社区种子 `state.world.points = world_borthpos.ids`。
                    for _mid, _proto in ((9105, "CSProtoWorldMapPointSync"),
                                         (9126, "CSProtoWorldMapMarkListSync")):
                        try:
                            _b = rp.b_9105(b"")[0] if _mid == 9105 else b""
                            fr = st["tx"].seal(build_plain_frame(_mid, _b, plain[7:25]))
                            conn.sendall(fr)
                            log({"ev": "wm_pre_sent", "peer": peer, "msgId": _mid,
                                 "proto": _proto, "len": len(fr), "body_len": len(_b),
                                 "why": "wm_five"})
                        except OSError as e:
                            log({"ev": "wm_pre_fail", "peer": peer, "msgId": _mid, "err": str(e)})
                try:
                    fr = st["tx"].seal(build_plain_frame(9103, wb, plain[7:25]))
                    conn.sendall(fr)
                    WM_SENT[0] += 1
                    # body_sha256 对二进制体算；src.file_sha256 对文件原始字节算（= file-hash 口径）。
                    # 判据（todo #114）：本条 src.file_sha256 == 本轮生成文件的 file-hash。
                    log({"ev": "worldmap_sent", "peer": peer, "msgId": 9103, "len": len(fr),
                         "body_len": len(wb), "body": wb.hex()[:600],
                         "body_sha256": hashlib.sha256(wb).hexdigest(),
                         "src": wb_src, "n_sent": WM_SENT[0]})
                except OSError as e:
                    log({"ev": "worldmap_fail", "peer": peer, "err": str(e), "src": wb_src})
                # 11055 SceneModeChange{mode}：紧跟 9103（参考实现 worldSync：9103 → 11055）
                # mode 选取序：--wm-mode-seq 首值（后续由 wm_live_loop 轮换探针）→ --scene-mode → --wm-mode-file 热读。
                _mode = WM_MODE_SEQ[0] if WM_MODE_SEQ else SCENE_MODE
                if _mode is None:
                    _mode = load_scene_mode()
                if _mode is not None:
                    send_scene_mode(conn, st["tx"], plain[7:25], _mode)
                if WM_FIVE:
                    try:
                        fr = st["tx"].seal(build_plain_frame(9147, b"", plain[7:25]))
                        conn.sendall(fr)
                        log({"ev": "wm_checkpoint_sent", "peer": peer, "msgId": 9147,
                             "proto": "CSProtoWorldCheckpointSync", "len": len(fr), "body_len": 0})
                    except OSError as e:
                        log({"ev": "wm_checkpoint_fail", "peer": peer, "err": str(e)})
                # --task-sync-on scene：场景帧全序（9105/9126/9103/11055/9147）发完后再推 9853。
                # 依据（2026-12-09 实测）：5001 时点 = 登录应答同一毫秒，TaskStore 尚未就绪
                #   ⇒ 客户端 `m_nowPlayId` 仍 -1、任务面空，`TaskRecovery(27)` 不解除、输入被禁。
                # 独立哨兵 `task_sync_scene_done`：允许与 5001 触发点各推一次（差分体合并不删）。
                if (TASK_SYNC and TASK_SYNC_ON in ("scene", "both") and st["tx"] is not None
                        and not st.get("task_sync_scene_done")
                        and (TASK_SYNC_EVERY or not TASK_SYNC_SENT[0])):
                    if push_task_sync(conn, st["tx"], plain[7:25], "push@scene", peer, st):
                        st["task_sync_scene_done"] = True
            else:
                log({"ev": "worldmap_empty", "peer": peer, "src": wb_src})
            if WM_BATTLE:
                _frames = [(10006, "SCHeroAttrInfoSync")]
                if WM_OBJBATTLE:
                    _frames.append((10009, "SCObjBattleInfoSync"))
                for _mid, _proto in _frames:
                    try:
                        fr = st["tx"].seal(build_plain_frame(_mid, b"", plain[7:25]))
                        conn.sendall(fr)
                        log({"ev": "wm_battle_sent", "peer": peer, "msgId": _mid,
                             "proto": _proto, "len": len(fr)})
                    except OSError as e:
                        log({"ev": "wm_battle_fail", "peer": peer, "msgId": _mid, "err": str(e)})
        # --task-sync 兜底分支：若客户端某天主动发 9853（当前证据：从不发），仍回一份同体。
        # 主路径是上面的「9100 时主动推」；两条路径共用 build_task_sync_body（与 k198 同构编码）。
        # 应答帧走 st["tx"].seal（与 9103 同路）。
        if TASK_SYNC and mid == 9853 and st["tx"] is not None:
            tb = build_task_sync_body(TASK_SYNC_TASK, TASK_SYNC_NODE, TASK_SYNC_VALUES)
            try:
                fr = st["tx"].seal(build_plain_frame(9853, tb, plain[7:25]))
                conn.sendall(fr)
                log({"ev": "task_sync_sent", "peer": peer, "msgId": 9853, "len": len(fr),
                     "body_len": len(tb), "body_sha256": hashlib.sha256(tb).hexdigest(),
                     "task": TASK_SYNC_TASK, "node": TASK_SYNC_NODE, "values": TASK_SYNC_VALUES})
            except OSError as e:
                log({"ev": "task_sync_fail", "peer": peer, "err": str(e)})
        return
    # ---- 明文帧：先反解 Translator XOR 再解析 ----
    plain = deobfuscate(d)
    ln = int.from_bytes(plain[0:4], "big")
    mid = int.from_bytes(plain[5:7], "big")
    if ln != len(plain) or not (25 <= ln <= 1048576):
        log({"ev": "tcp_bad_frame", "peer": peer, "len": len(d), "declared": ln, "hex": d.hex()})
        return
    log({"ev": "tcp_data", "peer": peer, "len": len(d), "flag": flag, "msgId": mid,
         "body_len": len(plain) - 25, "body": plain[25:].hex()[:1200]})
    if mid == 5001:
        # 字段 41 = crypto_version / 27 = device_grade（判例 csenter-game-field27-device-grade）
        info = parse_enter_game_fields(bytes(plain[25:]))
        cp = info["client_public_key"]
        if cp is not None:
            material = SERVER_HS.derive(cp)
            st["client_pub"] = cp
            st["material"] = material
            st["rx"] = gc.GcmDirection.server_recv(material)
            st["tx"] = gc.GcmDirection.server_send(material)
            fp = persist_material(cp, material, info["crypto_version"])
            log({"ev": "key_derived", "peer": peer, "crypto_version": info["crypto_version"],
                 "device_grade": info["device_grade"],
                 "client_pub": cp.hex(), "server_pub": SERVER_HS.pub.hex(),
                 "material_sha256": fp, "file": MATERIAL_FILE})
        else:
            log({"ev": "enter_game_no_pub", "peer": peer,
                 "crypto_version": info["crypto_version"], "device_grade": info["device_grade"]})
    if REPLY_TOKEN and mid == 5001 and not st["answered"]:
        st["answered"] = True
        tail = bytes(plain[7:25])
        body = load_token_body()
        data_head = None
        ab = 0  # --ab-data 轮次：0=未启用 / 1=A（0A 02 1A 00）/ 2=B（0A 00）
        # 请求字段先落一条（不论是否发后续帧）：k155_frames_check 拿它做交叉校验
        t_req = parse_tail(tail)
        ent = parse_enter_game_fields(bytes(plain[25:]))
        log({"ev": "enter_game_req", "peer": peer,
             "reconnect": ent["reconnect"], "ntf_seq": ent["ntf_seq"],
             "crypto_version": ent["crypto_version"], "device_grade": ent["device_grade"],
             "seq": t_req["seq"], "push_seq": t_req["push_seq"], "error": t_req["error"]})
        if REPLY_ENTER_GAME:
            # #103：帧序 / seq·pushSeq / 字段 2·9·10·14 全部由 build_login_frames 决定（契约见该函数）。
            #   5014(未加密) → 5011 → [5015 仅 reconnect, enter_type=3] → 5001(GCM, 末位)
            if AB_DATA:
                AB_N[0] += 1
                ab = 1 if AB_N[0] == 1 else 2
                if ab == 2:
                    # 阳性对照：data 段换成空 PlayerData `0a 00`，其余字段不动
                    data_head = b"\x0a\x00"
                log({"ev": "ab_data", "n": AB_N[0], "ab": ab,
                     "data_head": (data_head or b"\x0a\x02\x1a\x00").hex(), "peer": peer})
            ans, meta = build_login_frames(bytes(plain[25:]), tail, body, st["tx"],
                                           data_head=data_head)
            order, sent = meta["order"], meta["sent"]
        else:
            ans = build_tcp_frame(0x1396, body, tail)
            order, sent = [0x1396], []
        if REPLY_CHAIN:
            # 旧实验（已判死，保留兼容）：5014 之后客户端已 ChangeEncryptKey → 后续帧按 GCM 发
            if st["tx"] is not None:
                ans += st["tx"].seal(build_plain_frame(0x1397, sc_enter_game_type_body(), tail))
                ans += st["tx"].seal(build_plain_frame(0x1389, sc_enter_game_body(), tail))
            else:
                ans += build_tcp_frame(0x1397, sc_enter_game_type_body(), tail)
                ans += build_tcp_frame(0x1389, sc_enter_game_body(), tail)
            order = order + [0x1397, 0x1389]
            if st["tx"] is not None:
                # 心跳实验：5014 后每 2 s 发一个 GCM 5015，持续 12 s。
                def _beat(conn=conn, tx=st["tx"], tl=tail):
                    for i in range(6):
                        time.sleep(2.0)
                        try:
                            b = tx.seal(build_plain_frame(0x1397, sc_enter_game_type_body(), tl))
                            conn.sendall(b)
                            log({"ev": "beat_sent", "n": i + 1, "len": len(b)})
                        except Exception as e:
                            log({"ev": "beat_fail", "n": i + 1, "err": str(e)})
                            return
                threading.Thread(target=_beat, daemon=True).start()
        try:
            conn.sendall(ans)
            log({"ev": "tcp_ack_sent", "peer": peer, "msgId": 5014, "len": len(ans),
                 "frames": len(order), "order": order, "sent": sent, "ab": ab,
                 "server_pub": SERVER_HS.pub.hex(), "body_len": len(body), "hex": ans.hex()})
        except OSError as e:
            log({"ev": "tcp_ack_fail", "peer": peer, "err": str(e)})
        # --task-sync-on 5001/both：登录应答（含 5001 末位帧）发出后立刻推 9853。
        # 依据：`BeginFullReconnect` 每轮都清空 TaskStore（`ClearForFullReconnect`，E8 点 0x4D03006），
        #   而 9100 只在约一半连接出现 ⇒ 用 5001 让每个恢复周期都拿到 sync；每连接至多一次。
        if (TASK_SYNC and TASK_SYNC_ON in ("5001", "both") and st["tx"] is not None
                and not st.get("task_sync_done")
                and (TASK_SYNC_EVERY or not TASK_SYNC_SENT[0])):
            push_task_sync(conn, st["tx"], tail, "push@5001", peer, st)
    elif REPLY and not st["answered"]:
        # 旧 --reply 行为：回 5011 SCEnterGameCallbackStart（非握手实验，保留兼容）
        st["answered"] = True
        ans = build_tcp_frame(0x1393, enter_game_callback_body(), bytes(plain[7:25]))
        try:
            conn.sendall(ans)
            log({"ev": "tcp_ack_sent", "peer": peer, "msgId": 5011, "len": len(ans), "hex": ans.hex()})
        except OSError as e:
            log({"ev": "tcp_ack_fail", "peer": peer, "err": str(e)})


def poke_watch(sock):
    """gate→目标 poke：轮询 gate_poke.json（mtime/size 变化即触发），用绑定 32001 的同一 UDP socket 发包。
    判据：游戏内 udpstats.fromGate 增量 == count（包到达并被读）或 0（网络层/未到）。
    JSON 字段：tag / host / port / hex / count / interval_ms。"""
    last = None
    try:
        _st = os.stat(POKE_FILE)
        last = (_st.st_mtime_ns, _st.st_size)  # 启动时占位：避免重启即重放上一发 poke
    except FileNotFoundError:
        pass
    while True:
        try:
            stt = os.stat(POKE_FILE)
            sig = (stt.st_mtime_ns, stt.st_size)
            if sig != last:
                try:
                    with open(POKE_FILE, encoding="utf-8") as f:
                        obj = json.load(f)
                except Exception:
                    time.sleep(0.2)
                    continue
                last = sig
                tag = str(obj.get("tag", ""))
                host = str(obj.get("host", "127.0.0.1"))
                port = int(obj.get("port", 32099))
                payload = bytes.fromhex(str(obj.get("hex", "00")))
                count = max(1, int(obj.get("count", 1)))
                interval = float(obj.get("interval_ms", 100)) / 1000.0
                for i in range(count):
                    try:
                        sock.sendto(payload, (host, port))
                        log({"ev": "poke_sent", "tag": tag, "target": "%s:%d" % (host, port),
                             "n": i + 1, "len": len(payload)})
                    except OSError as e:
                        log({"ev": "poke_err", "tag": tag, "n": i + 1, "err": str(e)})
                    if interval > 0:
                        time.sleep(interval)
        except FileNotFoundError:
            pass
        except Exception as e:
            log({"ev": "poke_watch_err", "err": "%s: %s" % (type(e).__name__, e)})
        time.sleep(0.2)


def build_seg(conv, cmd, frg, wnd, ts, sn, una, payload=b"", off=PREFIX):
    body = struct.pack("<IBBHIIII", conv, cmd, frg, wnd, ts, sn, una, len(payload)) + payload
    return b"\x00" * off + body


_SNAP_DONE = {}


def _udp_snapshot(peer):
    """首个 1001：快照 UDP 表（找客户端 KCP socket 本地端口）。判据：peer 端口出现在表里 = socket 绑定。"""
    try:
        r = subprocess.run(["netstat", "-ano", "-p", "udp"], capture_output=True, text=True,
                           encoding="mbcs", errors="replace", timeout=5)
        rows = [ln.strip() for ln in (r.stdout or "").splitlines() if ln.strip().upper().startswith("UDP")]
        path = os.path.join(RUN_DIR, "kcp_netstat_%s.txt" % time.strftime("%H%M%S"))
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(rows))
        port = peer[1]
        hits = [x for x in rows if (":%d " % port) in x]
        log({"ev": "udp_snapshot", "peer": "%s:%d" % peer, "file": path, "rows": len(rows),
             "peer_port_in_table": len(hits) > 0, "peer_rows": hits[:4]})
    except Exception as e:
        log({"ev": "udp_snapshot_err", "err": "%s: %s" % (type(e).__name__, e)})


def udp_loop(sock, ack_only):
    peer = None
    max_sn = -1
    probed = False
    ack_seq = 0  # 我方 ACK 段的 sn 计数器（kcp2k 用 sn 做段标识/RTT，恒 0 会被当重复段）
    reply_sn = 0  # 我方 SCLogin PUSH 段序号（连续递增；与 ACK 段分开计）
    replied = {}  # peer -> set(已回复的客户端 sn)：同一 push 的 1.5x 重传只回一条 SCLogin
    while True:
        try:
            data, addr = sock.recvfrom(65535)
        except OSError as e:
            # 10054 = 上一个 sendto 打到无人监听端口后收到的 ICMP 端口不可达（Windows 特性）：
            # 不是致命错误，继续收。其它 OSError 记一行日志后继续，让线程存活可观测。
            log({"ev": "udp_recv_err", "errno": getattr(e, "errno", None), "err": str(e)})
            time.sleep(0.05)
            continue
        peer = addr
        p = parse_kcp(data)
        if p is None:
            log({"ev": "udp_unknown", "peer": "%s:%d" % addr, "len": len(data), "hex": data[:64].hex()})
            continue
        off, conv, cmd, frg, wnd, ts, sn, una, ln, payload = p
        log({
            "ev": "udp", "peer": "%s:%d" % addr, "off": off, "len": len(data),
            "conv": conv, "cmd": cmd, "frg": frg, "wnd": wnd, "ts": ts, "sn": sn, "una": una,
            "plen": ln, "payload": payload.hex()[:2000],
        })
        if cmd in (CMD_PUSH, CMD_WASK, CMD_WINS):
            max_sn = max(max_sn, sn)
            ts_now = int(time.time() * 1000) & 0xFFFFFFFF
            # 客户端 KCP = kcp2k（类族 `kcp2k.Kcp`：ParseAck/ParseUna/ParseFastack/AckPush/Input/Flush）。
            # 标准 KCP 的 ACK 段把「被确认的 sn」放在 **payload 内 4 字节小端**；空 payload 的 ACK
            # 在标准实现里等于什么都没确认 → 客户端继续 1.5× 退避重传（2026-12-03 实测 6 次后退线）。
            ack_seq += 1
            # 16 B sn 列表（4 个被确认 sn）：段长 20+16=36，命中客户端钩子特征长度 len36，
            # 用来把「ACK 到达客户端」从「未到达 / 到达但非特征长度」里分离出来。
            ack_pl = struct.pack("<IIII", sn, sn, sn, sn)
            ack = build_seg(conv, CMD_ACK, 0, 256, ts_now, ack_seq, max_sn + 1, ack_pl, off)
            sock.sendto(ack, addr)
            log({"ev": "ack_sent", "peer": "%s:%d" % addr, "una": max_sn + 1,
                 "ack_payload_sn": sn, "seg_sn": ack_seq, "plen": len(ack_pl)})
            if cmd == CMD_PUSH and payload and not _SNAP_DONE.get(peer):
                # 首个 1001：抓 UDP 表快照，判「客户端 KCP socket 的本地端口 == gate 看到的 peer 端口」
                try:
                    _p0 = deobfuscate(payload)
                    if int.from_bytes(_p0[5:7], "big") == 1001:
                        _SNAP_DONE[peer] = True
                        threading.Thread(target=_udp_snapshot, args=(peer,), daemon=True).start()
                except Exception:
                    pass
            # 探针包已撤（原：1 B payload 的 ACK + 4 B 空体 PUSH）。理由：长度非 4 倍数的小端 sn 列表
            # 在 kcp2k 里是坏包，会污染「ACK 是否被消费」的判据。见 F-推理现场/2026-12-03_kcp-login-line-5s-split/ §五。
        if UDP_LOGIN and cmd == CMD_PUSH and payload:
            # UDP 1001（CSProtoLogin）业务应答：解 Translator XOR → 若是 1001 帧 → 回 SCLogin(1001) KCP PUSH。
            # 两条纪律（2026-12-03 轮，todo #67）：
            #   ① 同一 sn 的 push 只回一条——客户端 1.5x 重传 6 次（sn 相同），否则回 6 条重复段全被丢；
            #   ② 回复段 sn 连续递增（kcp2k 用 sn 做段标识，恒 0 = 重复段 → 只消费 1 条）。
            try:
                plain = deobfuscate(payload)
                mid = int.from_bytes(plain[5:7], "big")
                if mid == 1001:
                    seen = replied.setdefault(addr, set())
                    if sn in seen:
                        log({"ev": "udp_login_dup", "peer": "%s:%d" % addr, "sn": sn})
                    else:
                        seen.add(sn)
                        reply_sn += 1
                        frame = build_tcp_frame(1001, sc_login_body())
                        seg = build_seg(conv, CMD_PUSH, 0, 256, ts_now, reply_sn, max_sn + 1, frame, off)
                        sock.sendto(seg, addr)
                        log({"ev": "udp_login_reply", "peer": "%s:%d" % addr, "seg_sn": reply_sn,
                             "sn_acked": sn, "seg_len": len(seg), "frame_len": len(frame), "msgId": 1001})
            except Exception as e:
                log({"ev": "udp_login_reply_err", "err": "%s: %s" % (type(e).__name__, e)})


def tcp_loop(sock):
    while True:
        try:
            c, addr = sock.accept()
        except OSError:
            return
        CONN_SEQ[0] += 1
        cid = CONN_SEQ[0]
        log({"ev": "tcp_accept", "peer": "%s:%d" % addr, "conn": cid})

        def serve(conn=c, peer=addr, cid=cid):
            _TLS.conn = cid
            _TLS.accept_ms = int(time.time() * 1000)
            st = {"peer": "%s:%d" % peer, "conn": cid, "answered": False, "material": None,
                  "rx": None, "tx": None, "client_pub": None,
                  "accept_ms": _TLS.accept_ms, "rx_frames": 0, "last_rx": None,
                  "close_reason": None, "close_errno": None}
            try:
                conn.settimeout(1.0)
                t0 = time.time()
                while CONN_TTL <= 0 or time.time() - t0 < CONN_TTL:
                    try:
                        d = conn.recv(65535)
                    except socket.timeout:
                        continue
                    except OSError as e:
                        # 🔴 旧版这里静默 break：RST / 本地中止与「60 s 超时」在日志上不可区分。
                        st["close_reason"] = "recv_err"
                        st["close_errno"] = getattr(e, "errno", None) or getattr(e, "winerror", None)
                        log({"ev": "tcp_recv_err", "peer": st["peer"],
                             "errno": st["close_errno"], "err": "%s: %s" % (type(e).__name__, e)})
                        break
                    if not d:
                        st["close_reason"] = "eof"
                        log({"ev": "tcp_eof", "peer": st["peer"],
                             "dur_ms": int(time.time() * 1000) - st["accept_ms"],
                             "rx_frames": st["rx_frames"], "last_rx": st["last_rx"]})
                        break
                    st["rx_frames"] += 1
                    st["last_rx"] = {"el_ms": int(time.time() * 1000) - st["accept_ms"], "len": len(d)}
                    try:
                        handle_tcp_data(conn, d, st)
                    except Exception as e:
                        log({"ev": "tcp_handler_err", "peer": st["peer"],
                             "err": "%s: %s" % (type(e).__name__, e)})
                if st["close_reason"] is None:
                    st["close_reason"] = "gate_timeout60"
            finally:
                try:
                    conn.close()
                except Exception:
                    pass
                log({"ev": "tcp_closed", "peer": st["peer"],
                     "reason": st["close_reason"] or "unknown",
                     "errno": st["close_errno"],
                     "dur_ms": int(time.time() * 1000) - st["accept_ms"],
                     "rx_frames": st["rx_frames"], "last_rx": st["last_rx"],
                     "ttl": CONN_TTL})

        threading.Thread(target=serve, daemon=True).start()


def main():
    ack_only = "--ack-only" in sys.argv
    u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    # 2026-12-05：原为 SO_REUSEADDR —— 两个 gate 可同时绑 32001，客户端连接被静默分裂。
    # 本轮实测：我方 gate 只收到 `tcp_accept → tcp_eof`，客户端 5001 打到了并行会话的 gate，
    # 两边日志都「看起来没收到包」，实际是两个进程在分食同一个端口。
    # 改 SO_EXCLUSIVEADDRUSE：第二个 gate 直接 bind 失败并退出 → 事故变显式。
    if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
        u.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
    else:
        u.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        u.bind(("127.0.0.1", 32001))
    except OSError as e:
        print("ERR|PORT_TAKEN|32001/UDP 已被另一个 gate 占用：%s" % e, file=sys.stderr)
        return 3
    try:
        # 关掉 SIO_UDP_CONNRESET：poke 打到没人监听的端口会回 ICMP 端口不可达，
        # 默认下一次 recvfrom 抛 10054 → 旧实现直接 return，UDP 线程静默死亡（2026-12-03 20:27 实测）。
        u.ioctl(getattr(socket, "SIO_UDP_CONNRESET", -1744830452), False)
    except Exception:
        pass
    t = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
        t.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
    else:
        t.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        t.bind(("127.0.0.1", 32001))
    except OSError as e:
        print("ERR|PORT_TAKEN|32001/TCP 已被另一个 gate 占用：%s" % e, file=sys.stderr)
        return 3
    t.listen(8)
    log({"ev": "listen", "tcp": 32001, "udp": 32001, "ack_only": ack_only,
         "reply_token": REPLY_TOKEN, "gcm_echo": ("all" if GCM_ECHO_ALL else ("core" if GCM_ECHO else False)),
         "server_pub": SERVER_HS.pub.hex(), "key_file": SRV_KEY_FILE,
         # todo #114：启动即回显「这一进程读的是哪一份体」——并行会话覆盖共享名时可一眼看出。
         "worldmap": WORLDMAP,
          "mask_reply": sorted(MASK_REPLY), "conn_ttl": CONN_TTL,
         # 回显必须反映**真实来源**：文件 > 账号 scenario > 共享死名（否则日志会把账号轮说成文件轮）
         "wm_body_file": (WM_BODY_FILE or
                          ("<account:%s>" % (ACCOUNT or {}).get("id") if ACCOUNT else WORLDMAP_FILE)),
         "wm_body_src": ("file" if WM_BODY_FILE else ("account" if ACCOUNT else "shared")),
         "wm_five": WM_FIVE, "wm_mode_seq": WM_MODE_SEQ, "wm_keep": WM_KEEP,
         # 账号层：起闸即锁定「这一进程按哪个账号下发」（切换账号 = 改 index.active 后重启闸）
         "account": (ACCOUNT or {}).get("id"),
         "account_stage": (ACCOUNT or {}).get("stage"),
         "account_player_id": (ACCOUNT or {}).get("player_id"),
         "account_scenario": (ACCOUNT or {}).get("scenario"),
         # 9853 任务面：起闸即回显「这轮开没开任务同步、发的是哪个任务」（默认关；D/14 §四十三）
         "task_sync": ({"task": TASK_SYNC_TASK, "node": TASK_SYNC_NODE, "on": TASK_SYNC_ON, "every": TASK_SYNC_EVERY, "values": TASK_SYNC_VALUES} if TASK_SYNC else False)})
    threading.Thread(target=tcp_loop, args=(t,), daemon=True).start()
    threading.Thread(target=poke_watch, args=(u,), daemon=True).start()
    udp_loop(u, ack_only)


if __name__ == "__main__":
    sys.exit(main())
