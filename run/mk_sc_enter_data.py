# -*- coding: utf-8 -*-
"""mk_sc_enter_data.py：生成 SCEnterGame(5001) 的 `data`（PlayerData）体，供 gate 的 `--data-file` 使用。

为什么存在：`playerManager.lua:131: attempt to index a nil value`（`setMainControlEntityId`）
  来自 `SetMainControl ← CheckFormationReady ← LoadFormation ← LoadPlayerTask`，
  而编队数据在 `PlayerData.group_mgrs`（字段 20）——当前 gate 只发 `0a 02 1a 00`
  （heros_info 空），客户端拿不到编队 → Lua 侧 index nil。

字段依据（均实读，非猜）：
  PlayerData        1 basic_info / 3 heros_info / 5 sbag / 6 attr / 8 soulessence / 20 group_mgrs
                    / 27 guide / 29 settings / 30 home_settings / 31 catch_world_boss / 32 custom
                    （dump.cs:2222xxx `Protocal.Cs.PlayerData`；Core.proto:32-44 同构）
  PlayerHerosInfo   1 heros(List<HeroItemInfo>) / 2 battle_infos(List<GroupHero>)   （dump.cs:2220831）
  HeroItemInfo      1 guid(ulong) / 2 hero_lv(uint) / 4 hero_rank / 16 conf_id / 7 hero_star …（dump.cs:2202172）
  GroupManager      1 groups(List<Group>) / 3 cur_group / 4 type / 5 last_group / 6 src（dump.cs:2210671）
  Group             1 id / 2 heros(List<GroupHeroPos>) / 3 group_name(bytes) / 4 control(ulong)（dump.cs:2210570）
  GroupHeroPos      1 hero_id(ulong) / 2 pet_id(ulong)                                 （dump.cs:2210513）
  GroupHero         1 hero_id / 2 hp / 3 sp / 4 skills / 5 buffs / 6 time / 7 alive_state / 8 rescue_val（dump.cs:2184685）
参考实现的 starter 约定（LurukaPS `src/player.js`）：
  · group_mgrs = [ {type:1, cur_group:1, last_group:1, groups:[10 个 Group]} , {type:6, …, groups:[]} ]
  · 每个 Group = { id:N, group_name:"队伍N", heros:[3 × {hero_id:'0', pet_id:'0'}], control:'0' }
  · installStarterHeroes：heros_info.heros=[main] 后，把 type=1 的 groups[0].heros[0].hero_id 与
    groups[0].control 都设为 main.guid（**这是「主控实体」的唯一来源**）

用法：
  py-run workspace:azupro/raw/azupro/run/mk_sc_enter_data.py                 # 生成 v1（编队最小集）→ run/sc_enter_data.hex
  py-run workspace:azupro/raw/azupro/run/mk_sc_enter_data.py --gui 10001 --conf 1001 --variant v2
变体：v0 = 现状 `0a 02 1a 00`（对照）· v1 = heros + group_mgrs · v2 = v1 + battle_infos
"""
import sys

OUT = None


def vint(n):
    out = bytearray()
    n = int(n)
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def tag(field, wt):
    return vint((field << 3) | wt)


def f_varint(field, value):
    return tag(field, 0) + vint(value)


def f_bytes(field, payload):
    return tag(field, 2) + vint(len(payload)) + payload


def main(argv):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    guid, conf, variant = 10001, 1001, "v1"
    for i, a in enumerate(argv):
        if a == "--gui" and i + 1 < len(argv):
            guid = int(argv[i + 1])
        elif a == "--conf" and i + 1 < len(argv):
            conf = int(argv[i + 1])
        elif a == "--variant" and i + 1 < len(argv):
            variant = argv[i + 1]

    # HeroItemInfo{1 guid, 2 hero_lv, 16 conf_id}
    hero = f_varint(1, guid) + f_varint(2, 1) + f_varint(16, conf)
    heros = f_bytes(1, hero)                      # PlayerHerosInfo.heros[0]

    # GroupHeroPos{1 hero_id}
    pos_main = f_varint(1, guid)
    pos_empty = b""                               # 空位（hero_id 缺省 = 0）
    group_heros = f_bytes(2, pos_main) + f_bytes(2, pos_empty) + f_bytes(2, pos_empty)
    # Group{1 id=1, 2 heros, 3 group_name, 4 control}
    group1 = f_varint(1, 1) + group_heros + f_bytes(3, "队伍1".encode("utf-8")) + f_varint(4, guid)
    # GroupManager{1 groups, 3 cur_group, 4 type, 5 last_group}
    gm_type1 = f_bytes(1, group1) + f_varint(3, 1) + f_varint(4, 1) + f_varint(5, 1)
    gm_type6 = f_varint(3, 1) + f_varint(4, 6) + f_varint(5, 1)

    if variant == "v2":
        # GroupHero{1 hero_id, 2 hp, 3 sp}
        battle = f_varint(1, guid) + f_varint(2, 1000) + f_varint(3, 100)
        heros_info = heros + f_bytes(2, battle)
    else:
        heros_info = heros

    if variant == "v0":
        data = b"\x1a\x00"                        # PlayerData{3 heros_info: {}}（= 现状 0a 02 1a 00 的 data 段）
    else:
        data = f_bytes(3, heros_info) + f_bytes(20, gm_type1) + f_bytes(20, gm_type6)

    # gate 的 data_head 是「字段 1 的完整编码」= 0a <len> <PlayerData>，这里一并包好
    wrapped = f_bytes(1, data)
    path = OUT
    with open(path, "w", encoding="utf-8") as f:
        f.write(wrapped.hex() + "\n")
    print("variant=%s guid=%d conf=%d" % (variant, guid, conf))
    print("len=%d B（含字段 1 包装）" % len(wrapped))
    print("hex=%s" % wrapped.hex())
    print("out=%s" % path)
    return 0


if __name__ == "__main__":
    import os
    OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sc_enter_data.hex")
    sys.exit(main(sys.argv))
