# -*- coding: utf-8 -*-
"""azupro gate k155 副本（⚠ 已被主文件吸收：#118a 2026-12-05——只看不跑）：
本副本的帧序 / seq·pushSeq / 5001 字段 2·9·10·14 / 11055 `scene_mode.txt` 热读已并入
`gate_server.py`（真机 PASS×11，见 `F/2026-12-05_gate-118-merge-four-criteria/`）。
保留目的只有一个：`k155_selftest.py gate_k155` 的回归对照。**不要再拿它跑实验轮**——
主文件才是唯一现役 gate。

azupro gate k155 副本：#103 帧序/字段对齐 + #105 11055（不改主文件 gate_server.py）。

k155（2026-12-04 上工-7）：按 LurukaPS `game.js::loginPackets` 对齐 5001 应答——
  帧序 5014(握手 unshift) → 5011 → [5015 仅 reconnect, enter_type=3] → 5001；
  seq/pushSeq 按 wire.js 头布局重建（响应保留 req.seq，推送 seq=0 且 pushSeq 递增）；
  5001 体补 2 reconnect / 9 ntf_seq / 10 req_seq / 14 global_zone_id；删 5011 字段 7/8 占位。
  9103 之后推 11055 SceneModeChange{mode}（--scene-mode / run/scene_mode.txt 热读）。
  日志 `tcp_ack_sent.sent` 给逐帧明文头；`run/k155_frames_check.py` 从 hex 自解校验。
  原 gate_server.py 的 --reply-chain / --ab-data 实验分支在本副本不保留。

v0.9.9 升级（todo #54）：
- 启动加载/生成服务端 X25519 密钥对（run/gate_server_x25519.json 持久，重连 pub 不变）
- 5001 CSEnterGame → 解析 clientPublicKey（字段 43）/ cryptoVersion（字段 27）
- 回 5014 SCEnterGameToken：字段 5 crypto_version=3 + 字段 7 server_public_key=真 32 B
- 按 D §七 公式算 40 B material（c2s||s2c），落 run/gate_material.json
- flag&4（GCM）帧 → GateGcmCipher.Open 解密（D §八），`gcm_open_ok` 为判据

用法：python gate_server.py [--reply-token] [--gcm-echo] [--ack-only]
判据：客户端加密帧可解 = 日志出现 gcm_open_ok（含明文 msgId/body）。
"""
import json
import os
import socket
import struct
import subprocess
import sys
import threading
import time

import gate_crypto as gc

LOG = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\gate_server.jsonl"
RUN_DIR = os.path.dirname(os.path.abspath(__file__))
for _i, _a in enumerate(sys.argv):
    if _a == "--log" and _i + 1 < len(sys.argv):
        LOG = os.path.abspath(sys.argv[_i + 1])
os.makedirs(os.path.dirname(LOG), exist_ok=True)
LOCK = threading.Lock()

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
# --time-skew <秒>：SCEnterGame 字段 4 `time` 加偏移（默认 0，不改既有行为）。
# 判据：偏移生效后客户端 `TimeUtility.get_NowServer()` 与本地差 ≈ 偏移值（证明 SyncServerTime 读的是我们下发的 time），
# 偏移 0 时差 ≈ 0。只影响时间字段，不动其它字段。
TIME_SKEW = 0
for _i, _a in enumerate(sys.argv):
    if _a == "--time-skew" and _i + 1 < len(sys.argv):
        TIME_SKEW = int(sys.argv[_i + 1])
GCM_ECHO = "--gcm-echo" in sys.argv
# --worldmap：收到客户端 9100 CSEnterWorldMap 后，推 9103 CSProtoWorldMapSync（体=WorldMapNotify）。
# 依据：coverage.json 9100 rsp=ProtoNullRsp（空体，现有 echo 已合法）；真正进场景靠服务端主动推 9103
# （LurukaPS `src/handlers/world.js:385` on('EnterWorldMap') → worldSync → push CSProtoWorldMapSync + return {}）。
# 体从 run/worldmap_notify.hex 热读（改文件即换体，不必重启 gate——换 gate 体等于踢客户端，见判例）。
WORLDMAP = "--worldmap" in sys.argv
WORLDMAP_FILE = os.path.join(RUN_DIR, "worldmap_notify.hex")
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
# k155：run/scene_mode.txt 热读（优先于 --scene-mode）——一轮里换 mode 不必重启 gate
SCENE_MODE_FILE = os.path.join(RUN_DIR, "scene_mode.txt")


def load_scene_mode():
    """返回本轮要下发的 scene_mode 行 id；None = 不发 11055。"""
    try:
        with open(SCENE_MODE_FILE, encoding="utf-8") as f:
            s = f.read().strip()
        if s:
            return int(s)
    except Exception:
        pass
    return SCENE_MODE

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
    """SCEnterGameCallbackStart(5011)：字段 1..5（tag 已实读，D §11.2）。#103 删掉旧的 7/8 占位。
    字段 1 reconnect 回显请求字段 6（参考实现 `reconnect: !!r.reconnect`）。"""
    now = int(time.time() * 1000)
    b = b"\x08" + bytes([1 if reconnect else 0])  # 1 reconnect（回显）
    b += b"\x10" + pb_varint(10001)    # 2 playerId
    b += b"\x18\x00"                   # 3 crcRandIndex = 0
    b += b"\x20" + pb_varint(now)      # 4 serverTime = now(ms)
    b += b"\x28\x00"                   # 5 timeOffset = 0
    return b


def sc_enter_game_type_body(enter_type=1):
    """5015 SCEnterGameType：字段 1 enter_type（pbmeta 实读，仅此 1 个字段）。
    #103：仅 reconnect 时发，且 enter_type=3（参考实现 game.js:2692-2694——type2 会丢弃 9853）。"""
    return b"\x08" + pb_varint(enter_type)


def sc_enter_game_body(reconnect=False, ntf_seq=0, req_seq=0, global_zone_id=908):
    """SCEnterGame（5001 的响应）：字段号 pbmeta 实读 1 data(PlayerData) / 2 reconnect / 3 time_zone /
    4 time / 5 time_msec / 6 player_id / 7 server_token / 8 rc4_key / 9 ntf_seq / 10 req_seq /
    11 line_id / 12 server_id / 13 node_id / 14 global_zone_id。#103 补齐 2/9/10/14。
    字段 3/4/5 = time_zone / time / time_msec（2026-12-04 补发；参照 LurukaPS `src/game.js::loginPackets`
    的 `time_zone:8 / time:unix 秒 / time_msec:毫秒余数`）。它们是 `SCEnterGame.ShouldSerialize{TimeZone,Time,TimeMsec}`
    的唯一置真来源：全 0/0/0 → `TimeUtils.ResetServerTimeForNewSession` + `SyncServerTime` 不执行（D §十六 结论 3/4）。
    字段 1 data = `0A 02 1A 00`（PlayerData{ heros_info(3): PlayerHerosInfo{} }）：
    SkillService.EnterGameHandler 三层解引用 data(+32) → herosInfo(+40) → battleInfos(+40)，
    data 为 null 才整段跳过；给出空 PlayerHerosInfo 后 battleInfos 已是空 List（new 后即就绪）
    → 0 次循环、不 NRE。依据 D §十 · F/2026-12-03_playerdata-structure/（tag=3 引历史 pbmeta，conditional）。"""
    b = b"\x0a\x02\x1a\x00"                        # 1 data(PlayerData) = { 3 heros_info: {} }
    b += b"\x10" + bytes([1 if reconnect else 0])  # 2 reconnect（回显请求字段 6；#103）
    b += b"\x18\x08"                               # 3 time_zone = 8（东八区）
    b += b"\x20" + pb_varint(int(time.time()) + TIME_SKEW)     # 4 time = unix 秒（+ --time-skew）
    b += b"\x28" + pb_varint(int(time.time() * 1000) % 1000)  # 5 time_msec = 毫秒余数（0..999）
    b += b"\x30" + pb_varint(10001)                 # 6 player_id = 10001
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
    🔴 旧 `gc.parse_enter_game` 取 27 当 crypto_version 是误读（27=device_grade，本机恰为 3）；
    41 才是 crypto_version（本机也是 3）。这里两个都读并各自落日志。"""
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


def build_login_frames(req_body, tail18, token_body, tx):
    """5001 应答的帧序列（#103，契约 = LurukaPS `game.js::loginPackets` L2684–2716）：
        5014(握手 unshift) → 5011 → [5015 仅 reconnect, enter_type=3] → 5001（reconnect 时 5001 在真实现里移尾，
        本副本无快照帧，故顺序恒等价）。
    seq/pushSeq（wire.js 编码循环 server.js L359–376）：
        token seq=0 push=req.push+1；5011 push=+2；5015 push=+3；
        5001 是响应 → seq=req.seq、pushSeq=当前 ntfSeq（不再自增）。
    返回 (wire_bytes, meta)；meta.sent 给逐帧明文头（供 k155_frames_check 自解校验）。"""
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
                                      req_seq=t["seq"], global_zone_id=908),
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
    """9103 WorldMapNotify 体：从 run/worldmap_notify.hex 热读（缺省空 = 不推）。

    字段号出处 proto/lua/proto/WorldMap.proto:428：1 cmd / 2 creator_id / 3 map_id /
    4 notify_id / 5 player_id / 6 map_info(WorldMap) / 9 chats / 10 zone_id /
    11 client_trans_data / 13 area_id / 14 area_line / 15 extra_data / 16 boss_refresh_infos。
    cmd 取值 WorldMapCmdType：WMCT_ENTER=256（dump.cs 2291245）/ WMCT_RELOAD_WORLD_FLOW=49。"""
    try:
        with open(WORLDMAP_FILE, encoding="utf-8") as f:
            return bytes.fromhex(f.read().strip())
    except Exception:
        return b""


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
        if GCM_ECHO and st["tx"] is not None and not (WORLDMAP and mid == 9100):
            if mid == 0x1396:
                ans_body = load_token_body()
            elif mid == 0x1393:
                ans_body = enter_game_callback_body()
            else:
                ans_body = b""
            ans = st["tx"].seal(build_plain_frame(mid, ans_body, plain[7:25]))
            try:
                conn.sendall(ans)
                log({"ev": "gcm_sent", "peer": peer, "msgId": mid, "len": len(ans),
                     "counter": int.from_bytes(ans[25:33], "big")})
            except OSError as e:
                log({"ev": "gcm_send_fail", "peer": peer, "err": str(e)})
        # --worldmap：9100 CSEnterWorldMap → 推 9103 CSProtoWorldMapSync（WorldMapNotify，体热读）
        # + 战斗同步：默认只发 10006（C# `BattleParser.OnSocket_10006`，空体安全）；
        #   10009 需 `--wm-objbattle`（消费方在 Lua，空体必报 battleAction.lua:137，见上方 flag 注释）
        # 依据（三段，均实读）：① `SceneService.Create` 里 `Register(9103, OnSyncWorldMapData)`
        #   与 `Register(9104, …)`（reports/wm3/pseudo/SceneService__Create.c，同 MethodInfo 槽 qword_19106AB88）
        # ② `OnSyncWorldMapData` 只在 `cmd == 49 || cmd == 256` 进 EnterSceneInternal，末句置 inScene=true
        # ③ LurukaPS `src/handlers/world.js:385` EnterWorldMap → worldSync(推 9103) + syncBattle → return {}
        if WORLDMAP and mid == 9100 and st["tx"] is not None:
            wb = load_worldmap_body()
            if WM_SENT[0] and not WM_EVERY:
                log({"ev": "worldmap_skip", "peer": peer, "n_sent": WM_SENT[0],
                     "why": "只推一次/进程（--wm-every 可每连接重推）"})
                return
            if wb:
                try:
                    fr = st["tx"].seal(build_plain_frame(9103, wb, plain[7:25]))
                    conn.sendall(fr)
                    WM_SENT[0] += 1
                    log({"ev": "worldmap_sent", "peer": peer, "msgId": 9103, "len": len(fr),
                         "body_len": len(wb), "body": wb.hex()[:600], "n_sent": WM_SENT[0]})
                except OSError as e:
                    log({"ev": "worldmap_fail", "peer": peer, "err": str(e)})
                # 11055 SceneModeChange{mode}：紧跟 9103（参考实现 worldSync：9103 → 11055）
                # k155：mode 从 run/scene_mode.txt 热读（优先）或 --scene-mode；None = 不发
                _mode = load_scene_mode()
                if _mode is not None:
                    try:
                        mb = b"\x08" + pb_varint(_mode)  # tag1 varint mode
                        fr = st["tx"].seal(build_plain_frame(11055, mb, plain[7:25]))
                        conn.sendall(fr)
                        log({"ev": "scenemode_sent", "peer": peer, "msgId": 11055,
                             "mode": _mode, "len": len(fr), "body": mb.hex()})
                    except OSError as e:
                        log({"ev": "scenemode_fail", "peer": peer, "err": str(e)})
            else:
                log({"ev": "worldmap_empty", "peer": peer})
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
        info = gc.parse_enter_game(bytes(plain[25:]))
        cp = info["client_public_key"]
        if cp is not None:
            material = SERVER_HS.derive(cp)
            st["client_pub"] = cp
            st["material"] = material
            st["rx"] = gc.GcmDirection.server_recv(material)
            st["tx"] = gc.GcmDirection.server_send(material)
            fp = persist_material(cp, material, info["crypto_version"])
            log({"ev": "key_derived", "peer": peer, "crypto_version": info["crypto_version"],
                 "client_pub": cp.hex(), "server_pub": SERVER_HS.pub.hex(),
                 "material_sha256": fp, "file": MATERIAL_FILE})
        else:
            log({"ev": "enter_game_no_pub", "peer": peer, "crypto_version": info["crypto_version"]})
    if REPLY_TOKEN and mid == 5001 and not st["answered"]:
        st["answered"] = True
        tail = bytes(plain[7:25])
        body = load_token_body()
        # k155（#103）：对齐后的帧序与 seq/pushSeq 全部由 build_login_frames 决定。
        #   5014(弱加密,首帧) → 5011 → [5015 仅 reconnect, enter_type=3] → 5001(GCM)
        parts, meta = build_login_frames(bytes(plain[25:]), tail, body, st["tx"])
        ent = meta["req"]
        log({"ev": "enter_game_req", "peer": peer,
             "reconnect": ent["reconnect"], "ntf_seq": ent["ntf_seq"],
             "crypto_version": ent["crypto_version"], "device_grade": ent["device_grade"],
             "seq": ent["seq"], "push_seq": ent["push_seq"], "error": ent["error"]})
        ans = parts  # build_login_frames 已返回拼接好的 wire bytes（勿再 join）
        try:
            conn.sendall(ans)
            log({"ev": "tcp_ack_sent", "peer": peer, "msgId": 5014, "len": len(ans),
                 "frames": len(parts), "order": meta["order"], "sent": meta["sent"],
                 "server_pub": SERVER_HS.pub.hex(), "body_len": len(body), "hex": ans.hex()})
        except OSError as e:
            log({"ev": "tcp_ack_fail", "peer": peer, "err": str(e)})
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
        log({"ev": "tcp_accept", "peer": "%s:%d" % addr})

        def serve(conn=c, peer=addr):
            st = {"peer": "%s:%d" % peer, "answered": False, "material": None,
                  "rx": None, "tx": None, "client_pub": None}
            try:
                conn.settimeout(1.0)
                t0 = time.time()
                while time.time() - t0 < 60:
                    try:
                        d = conn.recv(65535)
                    except socket.timeout:
                        continue
                    except OSError:
                        break
                    if not d:
                        log({"ev": "tcp_eof", "peer": st["peer"]})
                        break
                    try:
                        handle_tcp_data(conn, d, st)
                    except Exception as e:
                        log({"ev": "tcp_handler_err", "peer": st["peer"],
                             "err": "%s: %s" % (type(e).__name__, e)})
            finally:
                try:
                    conn.close()
                except Exception:
                    pass
                log({"ev": "tcp_closed", "peer": st["peer"]})

        threading.Thread(target=serve, daemon=True).start()


def main():
    ack_only = "--ack-only" in sys.argv
    u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    u.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    u.bind(("127.0.0.1", 32001))
    try:
        # 关掉 SIO_UDP_CONNRESET：poke 打到没人监听的端口会回 ICMP 端口不可达，
        # 默认下一次 recvfrom 抛 10054 → 旧实现直接 return，UDP 线程静默死亡（2026-12-03 20:27 实测）。
        u.ioctl(getattr(socket, "SIO_UDP_CONNRESET", -1744830452), False)
    except Exception:
        pass
    t = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    t.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    t.bind(("127.0.0.1", 32001))
    t.listen(8)
    log({"ev": "listen", "tcp": 32001, "udp": 32001, "ack_only": ack_only,
         "reply_token": REPLY_TOKEN, "gcm_echo": GCM_ECHO,
         "server_pub": SERVER_HS.pub.hex(), "key_file": SRV_KEY_FILE})
    threading.Thread(target=tcp_loop, args=(t,), daemon=True).start()
    threading.Thread(target=poke_watch, args=(u,), daemon=True).start()
    udp_loop(u, ack_only)


if __name__ == "__main__":
    main()
