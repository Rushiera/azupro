# -*- coding: utf-8 -*-
"""mk_sc_enter_data_k161：生成 SCEnterGame(5001) 的 `data`（PlayerData）体 → `run/sc_enter_data_k161.hex`。

为什么存在（#118 编队线）：`playerManager.lua:131: attempt to index a nil value`（`setMainControlEntityId`）
  栈 = Lua `setMainControlEntityId` ← `FormationComponent.SetMainControl(Action)` ← `PlayerManager.TriggerEvent`
  ← `LoadFormation` ← `LoadPlayerTask.OnStart`。当前 gate 默认体 `0a 02 1a 00` 只给空 `heros_info`，
  客户端侧没有可用的 hero / 编队 → Lua 取主控实体为 nil。

字段依据（dump.cs 实读，2026-12-05）：
  PlayerData        3 heros_info(PlayerHerosInfo) / 20 group_mgrs(List<GroupManager>)          dump.cs:2220954
  PlayerHerosInfo   1 heros(List<HeroItemInfo>) / 2 battle_infos(List<GroupHero>)             dump.cs:2220831
  HeroItemInfo      1 guid / 2 hero_lv / 4 hero_rank / 7 hero_star / 16 conf_id / 19 type      dump.cs:2202172
  GroupHero         1 hero_id / 2 hp / 3 sp / 6 time / 7 alive_state / 8 rescue_val             dump.cs:2184685
  GroupManager      1 groups / 3 cur_group / 4 type / 5 last_group / 6 src                    dump.cs:2210671
  Group             1 id / 2 heros(List<GroupHeroPos>) / 3 group_name / 4 control(ulong)       dump.cs:2210570
  GroupHeroPos      1 hero_id / 2 pet_id                                                     dump.cs:2210513
参考实现（LurukaPS `src/player.js::installStarterHeroes` + `heroData`）：
  · 主控实体 = `heros_info.heros[0].guid` → 同时写 `group_mgrs[type=1].groups[0].heros[0].hero_id`
    与 `...groups[0].control`；`heros[0].type = 1`（HT_MAIN）
  · guid = (1<<56) | (conf_id<<32) | account_id
  · 每个 Group 3 个位置（不足用空 GroupHeroPos 占位）

变体：
  v0 = `0a 02 1a 00`（现状对照）
  v1 = heros + group_mgrs（主控实体由 group_mgrs 提供）
  v2 = v1 + battle_infos（额外覆盖「主控实体来自战斗态」这条假设）
  v3 = v2 + basic_info 最小集（id/name/sex/lv；只有前面仍卡时才用）

用法：
  py-run workspace:azupro/raw/azupro/run/mk_sc_enter_data_k161.py                    # v2, conf=101010
  py-run workspace:azupro/raw/azupro/run/mk_sc_enter_data_k161.py --variant v1
  py-run workspace:azupro/raw/azupro/run/mk_sc_enter_data_k161.py --conf 199001 --gui 10001
产物：`run/sc_enter_data_k161.hex`（一行 hex，含字段 1 包装 `0a <len>`）
"""
import os
import sys

RUN = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(RUN, "sc_enter_data_k161.hex")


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


def f_varint(field, value):
    return vint((field << 3) | 0) + vint(value)


def f_bytes(field, payload):
    return vint((field << 3) | 2) + vint(len(payload)) + payload


def main(argv):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    variant, conf, account = "v2", 101010, 10001
    for i, a in enumerate(argv):
        if a == "--variant" and i + 1 < len(argv):
            variant = argv[i + 1]
        elif a == "--conf" and i + 1 < len(argv):
            conf = int(argv[i + 1])
        elif a == "--gui" and i + 1 < len(argv):
            account = int(argv[i + 1])

    guid = (1 << 56) | (conf << 32) | account          # LurukaPS heroData.guid 同式

    # HeroItemInfo{1 guid, 2 hero_lv, 4 hero_rank, 7 hero_star, 16 conf_id, 19 type}
    hero = (f_varint(1, guid) + f_varint(2, 1) + f_varint(4, 1)
            + f_varint(7, 0) + f_varint(16, conf) + f_varint(19, 1))
    heros_info = f_bytes(1, hero)                       # PlayerHerosInfo.heros[0]

    # GroupHero{1 hero_id, 2 hp, 3 sp, 7 alive_state}（battle_infos，v2+）
    if variant in ("v2", "v3"):
        battle = f_varint(1, guid) + f_varint(2, 1000) + f_varint(3, 100) + f_varint(7, 1)
        heros_info += f_bytes(2, battle)

    # GroupHeroPos{1 hero_id}：主控位 + 两个空位
    pos_main = f_varint(1, guid)
    pos_empty = b""
    group_heros = f_bytes(2, pos_main) + f_bytes(2, pos_empty) + f_bytes(2, pos_empty)
    # Group{1 id=1, 2 heros, 3 group_name, 4 control}
    group1 = (f_varint(1, 1) + group_heros + f_bytes(3, "队伍1".encode("utf-8"))
              + f_varint(4, guid))
    # GroupManager{1 groups, 3 cur_group, 4 type, 5 last_group}
    gm_type1 = f_bytes(1, group1) + f_varint(3, 1) + f_varint(4, 1) + f_varint(5, 1)
    gm_type6 = f_varint(3, 1) + f_varint(4, 6) + f_varint(5, 1)

    if variant == "v0":
        data = f_bytes(3, b"")                          # PlayerData{heros_info:{}}
    else:
        data = f_bytes(3, heros_info) + f_bytes(20, gm_type1) + f_bytes(20, gm_type6)
        if variant == "v3":
            # PlayerBasicInfo 最小集（1 id / 2 name(bytes) / 4 sex / 5 lv；字段号见 dump.cs:2220xxx）
            basic = (f_varint(1, account) + f_bytes(2, b"&AzurPlayer")
                     + f_varint(4, 2) + f_varint(5, 1))
            data = f_bytes(1, basic) + data

    wrapped = f_bytes(1, data)                          # SCEnterGame 字段 1 包装
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(wrapped.hex() + "\n")
    print("variant=%s conf=%d account=%d guid=%d" % (variant, conf, account, guid))
    print("data=%d B  wrapped=%d B" % (len(data), len(wrapped)))
    print("hex=%s" % wrapped.hex())
    print("out=%s" % OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
