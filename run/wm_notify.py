# -*- coding: utf-8 -*-
"""构造 9103 CSProtoWorldMapSync 的体（WorldMapNotify），落 run/worldmap_notify.hex。

gate 侧：`--worldmap` 时收到客户端 9100（CSEnterWorldMap）就热读该文件并推送 9103。
字段号出处：proto/lua/proto/WorldMap.proto:428（WorldMapNotify）/ 411（WorldMap）。

判据（客户端侧）：`SceneService.EnterSceneInternal` 被调（cmd==49||256）+ `inScene=true`。
静态依据：`reports/scene/pseudo/SceneService__OnSyncWorldMapData.c` L86-99
（cmd==49||256 → sub_1843C9910 EnterSceneInternal）；`EnterSceneInternal.c` L31 v5=get_mapId、
L49 用 mapId 设当前图、L126 `*(v3+64)=1`（<inScene> @0x40）。

用法：
  python wm_notify.py --map-id 100 --area-id 100004
  python wm_notify.py --map-id 100 --area-id 100004 --cmd 49 --out run/worldmap_notify_49.hex
"""
import argparse
import os

RUN_DIR = os.path.dirname(os.path.abspath(__file__))


def varint(v):
    out = bytearray()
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


def vu(field, value):
    """varint 字段（uint32/uint64/bool/enum）。value 为 None 时省略（protobuf 可选字段语义）。"""
    if value is None:
        return b""
    return tag(field, 0) + varint(int(value))


def vm(field, body):
    """嵌套 message 字段。"""
    if body is None:
        return b""
    return tag(field, 2) + varint(len(body)) + body


def zz(v):
    """sint32/sint64 的 zigzag 编码（`.cs.Position` 的 x/y/z 是 sint32）。"""
    v = int(v)
    return (v << 1) ^ (v >> 31)


def vs(field, value):
    """sint32 字段（wire type 0 + zigzag）。"""
    return tag(field, 0) + varint(zz(value))


def build(map_id, area_id, cmd=256, creator_id=10001, player_id=10001, notify_id=10001,
          area_line=None, client_trans_data=0, zone_id=0, exists=True, players=None):
    # WorldMap（WorldMap.proto:411）
    wm = b""
    wm += vu(1, creator_id)             # creator_id
    wm += vu(2, map_id)                 # map_id
    wm += vu(3, 1 if exists else 0)     # exist
    for p in (players or []):           # players（WorldMapPlayer：1 id / 3 status / 5 zone / 2 move）
        if isinstance(p, dict):
            pu = vu(1, p.get("id") or p.get("player_id"))
            if p.get("status") is not None:
                pu += vu(3, int(p["status"]))          # status
            if p.get("zone") is not None:
                pu += vu(5, int(p["zone"]))            # zone
            mv = p.get("move")
            if mv:
                mb = b""
                pos = mv.get("pos")
                if pos:
                    # MoveInfo.pos = .cs.Position{sint32 x=1,y=2,z=3}（CommonMsg.proto:699/758）
                    mb += vm(1, vs(1, pos[0]) + vs(2, pos[1]) + vs(3, pos[2]))
                if mv.get("angle") is not None:
                    mb += vu(3, int(mv["angle"]))
                if mv.get("area_id") is not None:
                    mb += vu(4, int(mv["area_id"]))
                if mv.get("move_status") is not None:
                    mb += vu(2, int(mv["move_status"]))
                pu += vm(2, mb)                        # WorldMapPlayer.move（repeated MoveInfo）
            wm += vm(4, pu)
        else:
            wm += vm(4, vu(1, int(p)))
    wm += vu(12, area_id)               # area_id
    if area_line is not None:
        wm += vu(13, area_line)         # area_line
    # WorldMapNotify（WorldMap.proto:428）
    body = b""
    body += vu(1, cmd)                  # cmd（WorldMapCmdType：WMCT_ENTER=256 / WMCT_RELOAD_WORLD_FLOW=49）
    body += vu(2, creator_id)           # creator_id
    body += vu(3, map_id)               # map_id  ← EnterSceneInternal 的 v5 = get_mapId
    body += vu(4, notify_id)            # notify_id
    body += vu(5, player_id)            # player_id
    body += vm(6, wm)                   # map_info（WorldMap）
    body += vu(10, zone_id)             # zone_id
    body += vu(11, client_trans_data)   # client_trans_data（回显请求字段 6）
    if area_id is not None:
        body += vu(13, area_id)         # area_id（顶层，WorldMapNotify 也有）
    if area_line is not None:
        body += vu(14, area_line)       # area_line
    return body


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--map-id", type=int, required=True)
    ap.add_argument("--area-id", type=int, default=None)
    ap.add_argument("--cmd", type=int, default=256)
    ap.add_argument("--creator-id", type=int, default=10001)
    ap.add_argument("--player-id", type=int, default=10001)
    ap.add_argument("--notify-id", type=int, default=10001)
    ap.add_argument("--area-line", type=int, default=None)
    ap.add_argument("--client-trans-data", type=int, default=0)
    ap.add_argument("--out", default=os.path.join(RUN_DIR, "worldmap_notify.hex"))
    ap.add_argument("--players", default="", help="逗号分隔的 player_id 列表（WorldMapPlayer，一般给自己）")
    a = ap.parse_args()
    plist = [int(x) for x in a.players.split(",") if x.strip()]
    body = build(a.map_id, a.area_id, cmd=a.cmd, creator_id=a.creator_id, player_id=a.player_id,
                 notify_id=a.notify_id, area_line=a.area_line, client_trans_data=a.client_trans_data,
                 players=plist)
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(body.hex())
    print("map_id=%d area_id=%s cmd=%d len=%d -> %s" % (a.map_id, a.area_id, a.cmd, len(body), a.out))
    print("hex=%s" % body.hex())


if __name__ == "__main__":
    main()
