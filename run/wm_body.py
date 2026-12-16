# -*- coding: utf-8 -*-
"""生成 9103 CSProtoWorldMapSync 的体（Protocal.Cs.WorldMapNotify），落到 run/worldmap_notify.hex。

依据（全部静态，dump.cs + 参考实现）：
1. 客户端 9100 CSEnterWorldMap 无 OnSocket_9100 处理器；9103 才有 ——
   `WorldParser.OnSocket_9103(int errorCode, WorldMapNotify data)`（dump.cs:500731，RVA 0x26F1ED0）。
2. 常量：CSProtoWorldMapSync = 9103（dump.cs:2153560）；CSProtoEnterWorldMap = 9100（:2153558）。
3. 9100 的直接应答是空体（LurukaPS coverage：rsp=ProtoNullRsp；其 on('EnterWorldMap') 返回 {}）——
   真正「进场景」的帧是服务端主动推 9103；客户端只在 cmd ∈ {256 WMCT_ENTER, 49 WMCT_RELOAD_WORLD_FLOW}
   时走 EnterScene / CutWorld（LurukaPS `src/sync-delta.js` 注释与 `src/handlers/world.js:301/311`）。
4. 字段号（dump.cs，[ProtoMember] 直接在 dump 里可见，不需要 pbmeta）：
   WorldMapNotify：1 cmd / 2 creator_id / 3 map_id / 4 notify_id / 5 player_id / 6 map_info(WorldMap) /
                   9 chats / 10 zone_id / 11 client_trans_data / 13 area_id / 14 area_line /
                   15 extra_data / 16 boss_refresh_infos
   WorldMap      ：1 creator_id / 2 map_id / 3 exist / 4 players(List<WorldMapPlayer>) / 9 objs /
                   10 default_objs / 11 del_objs / 12 area_id / 13 area_line / 14 campaign_start / 15 map_ele
   WorldMapPlayer：1 player_id / 2 move(List<MoveInfo>) / 3 status / 4 host / 5 zone / ...
   WorldMapCmdType：WmctEnter = 256（dump.cs:2291245）/ WmctReloadWorldFlow = 49（:2291239）
5. 体形状参照 LurukaPS `worldSync()`（src/handlers/world.js:265-284）：
   { cmd, creator_id, map_id, player_id, notify_id, zone_id, client_trans_data, map_info{...} }

map_id：客户端本局 9100 请求里 map_id=0（PlayerData 为空 → 无存档世界），所以必须由服务端指定。
取 TDGameTable 的 HOME_ID（回落常量 DefaultHomeSceneId = 700，dump.cs:1159648）。

用法：
  py-run workspace:azupro/raw/azupro/run/wm_body.py --map-id 700 --player-id 10001 --client-trans-data 0
  py-run workspace:azupro/raw/azupro/run/wm_body.py --print        # 只打印 hex，不落盘
"""
import argparse
import os
import struct
import sys

RUN_DIR = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get("WM_OUT") or os.path.join(RUN_DIR, "worldmap_notify_k98.hex")

WMCT_ENTER = 256          # WorldMapCmdType.WmctEnter
WMCT_RELOAD_WORLD_FLOW = 49


def varint(v):
    out = bytearray()
    v = int(v) & 0xFFFFFFFFFFFFFFFF
    while True:
        b = v & 0x7F
        v >>= 7
        if v:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def tag(field, wire):
    return varint((field << 3) | wire)


def f_varint(field, v):
    return tag(field, 0) + varint(v)


def f_bytes(field, b):
    return tag(field, 2) + varint(len(b)) + b


def world_map_player(player_id, status=0, zone=0):
    b = f_varint(1, player_id)      # player_id
    if status:
        b += f_varint(3, status)    # status
    if zone:
        b += f_varint(5, zone)      # zone
    return b


def world_map(creator_id, map_id, area_id=0, area_line=0, players=None, exist=True):
    b = f_varint(1, creator_id)     # creator_id
    b += f_varint(2, map_id)        # map_id
    if exist:
        b += f_varint(3, 1)         # exist = true
    for p in (players or []):
        b += f_bytes(4, p)          # players
    if area_id:
        b += f_varint(12, area_id)
    if area_line:
        b += f_varint(13, area_line)
    return b


def world_map_notify(cmd, creator_id, map_id, player_id, map_info,
                     zone_id=0, client_trans_data=0, area_id=0, area_line=0, notify_id=None):
    b = f_varint(1, cmd)                     # cmd (WorldMapCmdType)
    b += f_varint(2, creator_id)             # creator_id
    b += f_varint(3, map_id)                 # map_id
    b += f_varint(4, notify_id or player_id)  # notify_id
    b += f_varint(5, player_id)              # player_id
    if map_info:
        b += f_bytes(6, map_info)            # map_info
    if zone_id:
        b += f_varint(10, zone_id)
    if client_trans_data:
        b += f_varint(11, client_trans_data)
    if area_id:
        b += f_varint(13, area_id)
    if area_line:
        b += f_varint(14, area_line)
    return b


def build(map_id, player_id, client_trans_data=0, area_id=0, area_line=0, cmd=WMCT_ENTER):
    players = [world_map_player(player_id)]
    mi = world_map(player_id, map_id, area_id=area_id, area_line=area_line, players=players)
    return world_map_notify(cmd, player_id, map_id, player_id, mi,
                            zone_id=0, client_trans_data=client_trans_data,
                            area_id=area_id, area_line=area_line)


def parse_body(b):
    """极简 protobuf 解析（只解 varint / LEN 两层，用于自检与 MQ 日志）。"""
    out = []
    i = 0
    n = len(b)
    while i < n:
        k = shift = 0
        v = 0
        while True:
            c = b[i]
            i += 1
            v |= (c & 0x7F) << shift
            shift += 7
            if not (c & 0x80):
                break
        f, wire = v >> 3, v & 7
        if wire == 0:
            x = 0
            shift = 0
            while True:
                c = b[i]
                i += 1
                x |= (c & 0x7F) << shift
                shift += 7
                if not (c & 0x80):
                    break
            out.append((f, "varint", x))
        elif wire == 2:
            ln = 0
            shift = 0
            while True:
                c = b[i]
                i += 1
                ln |= (c & 0x7F) << shift
                shift += 7
                if not (c & 0x80):
                    break
            out.append((f, "bytes", b[i:i + ln].hex()))
            i += ln
        else:
            out.append((f, "wire%d" % wire, None))
            break
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--map-id", type=int, default=700)
    ap.add_argument("--player-id", type=int, default=10001)
    ap.add_argument("--client-trans-data", type=int, default=0)
    ap.add_argument("--area-id", type=int, default=0)
    ap.add_argument("--area-line", type=int, default=0)
    ap.add_argument("--cmd", type=int, default=WMCT_ENTER)
    ap.add_argument("--print", dest="dry", action="store_true")
    a = ap.parse_args()
    body = build(a.map_id, a.player_id, a.client_trans_data, a.area_id, a.area_line, a.cmd)
    hexs = body.hex()
    print("len=%d body=%s" % (len(body), hexs))
    for f, k, v in parse_body(body):
        if k == "bytes" and len(str(v)) > 80:
            v = str(v)[:80] + "..."
        print("  field %-2d %-6s %s" % (f, k, v))
    if not a.dry:
        with open(OUT, "w", encoding="utf-8") as f:
            f.write(hexs + "\n")
        print("written -> %s" % OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
