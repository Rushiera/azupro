# -*- coding: utf-8 -*-
"""k167_sc_enter_data.py —— 生成/校验 SCEnterGame(5001) 字段 1 `data`（PlayerData）体。

为什么存在：`playerManager.lua:131: attempt to index a nil value`（`setMainControlEntityId`
← `FormationComponent.SetMainControl` ← `CheckFormationReady` ← `LoadFormation` ← `LoadPlayerTask`）
⇒ 编队数据必须由服务端下发。本脚本把「字段号」与「hero/conf_id 合法性」一起钉住，
并把产物结构**回解校验**（9103 那轮的 `32 0d` vs `32 0c` 长度错就是这么栽的）。

字段依据（全部 dump.cs 实读，非猜）：
  PlayerData          1 basic_info · **3 heros_info** · 5 sbag_infos · 6 attr_infos · 8 soulessence_infos
                      · **20 group_mgrs** · 27 guide_infos · 29 settings · 30 home_settings
                      · 31 catch_world_boss_info · 32 custom_options        （dump.cs:2220982-2221003）
  PlayerHerosInfo     1 heros(List<HeroItemInfo>) · 2 battle_infos(List<GroupHero>)（dump.cs:2220841-2220844）
  HeroItemInfo        1 guid(ulong) · 2 hero_lv · 4 hero_rank · 7 hero_star · 12 pet_id · 16 conf_id（dump.cs:2202211-）
  GroupManager        1 groups · 3 cur_group · 4 type · 5 last_group · 6 src（dump.cs:2210683-2210693）
  Group               1 id · 2 heros(List<GroupHeroPos>) · 3 group_name(bytes) · 4 control(ulong)（dump.cs:2210582-）
  GroupHeroPos        1 hero_id · 2 pet_id（dump.cs:2210521-2210524）
  GroupHero           1 hero_id · 2 hp · 3 sp · 4 skills · 5 buffs · 6 time · 7 alive_state · 8 rescue_val（dump.cs:2184701-）

conf_id 必须**在 `hero` 表内**（否则 HeroCreateData 取不到配置 → 实体创建失败 → Lua 仍 nil）：
  本脚本默认从 MMap 容器离线读 `hero` 表（k166 的解析器），挑第一个 `isUsable=1` 且 `isCollect=1` 的行。

用法：
  py-run workspace:azupro/raw/azupro/run/k167_sc_enter_data.py                 # 生成 v2 → run/sc_enter_data_k167.hex
  py-run workspace:azupro/raw/azupro/run/k167_sc_enter_data.py --verify        # 重新生成并回解校验（打印结构树）
  py-run workspace:azupro/raw/azupro/run/k167_sc_enter_data.py --variant v0 --out <path>
变体：v0 = `1a 00`（PlayerData{heros_info:{}}，旧 gate 内建值）· v1 = heros + group_mgrs · v2 = v1 + battle_infos · v3（默认）= v2 + basic_info
"""
import json
import os
import struct
import sys

RUN = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RUN)
import k166_read_table as K  # noqa: E402  （复用容器解析：单点真相源）

OUT = os.path.join(RUN, "sc_enter_data_k167.hex")
GUID = 10001          # 玩家侧 hero 实例 guid（客户端只要求「同一个值串起来」）
PLAYER_ID = 10001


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


def tag(f, wt):
    return vint((f << 3) | wt)


def f_varint(f, v):
    return tag(f, 0) + vint(v)


def f_bytes(f, payload):
    return tag(f, 2) + vint(len(payload)) + payload


def pick_hero():
    """从 hero 表挑一个可用英雄（conf_id）；失败回落 101003 并在 stderr 出声。"""
    try:
        dec, entries = K.load()
        t = K.Table(dec, entries["hero"], "hero")
        for r in range(t.rows):
            d = dict(zip(t.names, t.row(r)))
            if d.get("isUsable") == 1 and d.get("isCollect") == 1:
                return int(d["id"]), "table"
    except Exception as exc:  # noqa: BLE001
        print("WARN|hero_table_unavailable|%s" % exc)
    return 101003, "fallback"


def build(variant, conf_id, guid=None, player_id=None, basic=None):
    """生成 SCEnterGame 字段 1 的完整 hex 字节（含 `0a <len>` 包装）。

    参数（除前两个外全部可选，默认值 = 2026-12-05 r3 PASS 轮同构）：
      guid       hero 实例 guid（默认 10001；PASS 轮用 72491428684506897）
      player_id  SCEnterGame.player_id 与 PlayerBasicInfo.id（默认 10001；账号层给）
      basic      PlayerBasicInfo 覆盖 dict（id/zone_id/name/lv/is_created/skip_guide/map_id）
    """
    g = GUID if guid is None else int(guid)
    pid = PLAYER_ID if player_id is None else int(player_id)
    # HeroItemInfo{1 guid · 2 hero_lv · 4 hero_rank · 7 hero_star · 16 conf_id · 19 type}
    # 4/7/19 依据 k161 轮已 PASS 的体（F/2026-12-05…）：缺 19 type / 7 alive_state 的体仍报 Lua nil。
    hero = (f_varint(1, g) + f_varint(2, 1) + f_varint(4, 1) + f_varint(7, 0)
            + f_varint(16, conf_id) + f_varint(19, 1))
    heros = f_bytes(1, hero)                      # PlayerHerosInfo.heros[0]

    # 编队（主控实体的来源：Group.control + 首个 heros[0].hero_id）
    pos_main = f_varint(1, g)                     # GroupHeroPos{1 hero_id}
    pos_empty = b""                               # 空位（默认值省编码）
    group_heros = f_bytes(2, pos_main) + f_bytes(2, pos_empty) + f_bytes(2, pos_empty)
    group1 = (f_varint(1, 1) + group_heros + f_bytes(3, "队伍1".encode("utf-8"))
              + f_varint(4, g))                   # Group{1 id, 2 heros, 3 name, 4 control}
    gm_type1 = f_bytes(1, group1) + f_varint(3, 1) + f_varint(4, 1) + f_varint(5, 1)
    gm_type6 = f_varint(3, 1) + f_varint(4, 6) + f_varint(5, 1)   # 无 groups 的第二类管理器

    # PlayerBasicInfo{1 id · 2 zone_id · 3 name · 6 lv · 31 is_created · 33 skip_guide · 38 map_id}
    # 字段号出处 dump.cs PlayerBasicInfo；31/33/38 实读见 F/2026-12-05_formation-body-and-account-forensics §3.2
    bi = {"id": pid, "zone_id": 1, "name": "local", "lv": 1,
          "is_created": 1, "skip_guide": 1, "map_id": 701}
    if basic:
        bi.update({k: v for k, v in basic.items() if v is not None})
    basic_body = (f_varint(1, bi["id"]) + f_varint(2, bi["zone_id"])
                  + f_bytes(3, str(bi["name"]).encode("utf-8")) + f_varint(6, bi["lv"])
                  + f_varint(31, bi["is_created"]) + f_varint(33, bi["skip_guide"])
                  + f_varint(38, bi["map_id"]))

    # GroupHero{1 hero_id · 2 hp · 3 sp · 7 alive_state}
    battle = f_varint(1, g) + f_varint(2, 1000) + f_varint(3, 100) + f_varint(7, 1)

    if variant == "v0":
        data = b"\x1a\x00"
    elif variant == "v1":
        data = f_bytes(3, heros) + f_bytes(20, gm_type1) + f_bytes(20, gm_type6)
    elif variant == "v2":  # heros(完整 hero 项) + battle_infos + group_mgrs（= k161 PASS 同构）
        data = (f_bytes(3, heros + f_bytes(2, battle))
                + f_bytes(20, gm_type1) + f_bytes(20, gm_type6))
    elif variant == "v3n":  # 只有 basic_info、无编队（教程 / 新号态：is_created=0 + 编队为空）
        data = f_bytes(1, basic_body)
    else:  # v3（默认）= v2 + basic_info（is_created / map_id 等客户端可能读的面）
        data = (f_bytes(1, basic_body) + f_bytes(3, heros + f_bytes(2, battle))
                + f_bytes(20, gm_type1) + f_bytes(20, gm_type6))
    return f_bytes(1, data)                       # gate 侧 data_head = 「字段 1 的完整编码」


# ---- 回解校验（wire 级，不看生成代码，只看产物字节） ----

NAMES = {
    "sc": {"1": "data"},
    "pd": {"1": "basic_info", "3": "heros_info", "5": "sbag_infos", "6": "attr_infos",
           "8": "soulessence_infos", "20": "group_mgrs", "27": "guide_infos", "29": "settings",
           "30": "home_settings", "31": "catch_world_boss_info", "32": "custom_options"},
    "hi": {"1": "heros", "2": "battle_infos"},
    "hero": {"1": "guid", "2": "hero_lv", "4": "hero_rank", "7": "hero_star", "12": "pet_id", "16": "conf_id"},
    "bi": {"1": "id", "2": "zone_id", "3": "name", "4": "sex", "6": "lv", "31": "is_created", "38": "map_id"},
    "gm": {"1": "groups", "3": "cur_group", "4": "type", "5": "last_group", "6": "src"},
    "g": {"1": "id", "2": "heros", "3": "group_name", "4": "control"},
    "ghp": {"1": "hero_id", "2": "pet_id"},
    "gh": {"1": "hero_id", "2": "hp", "3": "sp", "4": "skills", "5": "buffs"},
}
SUB = {("sc", 1): "pd", ("pd", 1): "bi", ("pd", 3): "hi", ("hi", 1): "hero", ("hi", 2): "gh",
       ("pd", 20): "gm", ("gm", 1): "g", ("g", 2): "ghp"}


def walk(buf, depth, ctx, out):
    p = 0
    while p < len(buf):
        key = 0
        shift = 0
        while True:
            b = buf[p]
            p += 1
            key |= (b & 0x7F) << shift
            shift += 7
            if not (b & 0x80):
                break
        f, wt = key >> 3, key & 7
        nm = NAMES.get(ctx, {}).get(str(f), "f%d?" % f)
        if wt == 0:
            v = 0
            shift = 0
            while True:
                b = buf[p]
                p += 1
                v |= (b & 0x7F) << shift
                shift += 7
                if not (b & 0x80):
                    break
            out.append("%s%s=%d" % ("  " * depth, nm, v))
        elif wt == 2:
            ln = 0
            shift = 0
            while True:
                b = buf[p]
                p += 1
                ln |= (b & 0x7F) << shift
                shift += 7
                if not (b & 0x80):
                    break
            sub = buf[p:p + ln]
            p += ln
            nxt = SUB.get((ctx, f))
            out.append("%s%s[%d B]" % ("  " * depth, nm, ln))
            if nxt and ln:
                walk(sub, depth + 1, nxt, out)
            elif ln and all(32 <= c < 127 for c in sub):
                out.append("%s  ascii=%r" % ("  " * depth, sub.decode("ascii")))
        else:
            out.append("%s%s(wt=%d 未处理)" % ("  " * depth, nm, wt))
            break
    return out


def verify(hexstr):
    buf = bytes.fromhex(hexstr)
    print("wire_len=%d B（含字段 1 包装）" % len(buf))
    for line in walk(buf, 1, "sc", []):
        print(line)


def main(argv):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    variant = "v3"
    out = OUT
    do_verify = "--verify" in argv
    conf_override = None
    guid = None
    for i, a in enumerate(argv):
        if a == "--variant" and i + 1 < len(argv):
            variant = argv[i + 1]
        elif a == "--out" and i + 1 < len(argv):
            out = os.path.abspath(argv[i + 1])
        elif a == "--conf" and i + 1 < len(argv):
            conf_override = int(argv[i + 1])
        elif a == "--guid" and i + 1 < len(argv):
            guid = int(argv[i + 1])
    if "--check" in argv and argv.index("--check") + 1 < len(argv):
        chk = os.path.abspath(argv[argv.index("--check") + 1])
        with open(chk, encoding="utf-8") as f:
            verify(f.read().strip())
        return 0
    conf, src = (conf_override, "cli") if conf_override else pick_hero()
    body = build(variant, conf, guid)
    with open(out, "w", encoding="utf-8") as f:
        f.write(body.hex() + "\n")
    print("variant=%s conf_id=%d(%s) guid=%d player=%d"
          % (variant, conf, src, GUID if guid is None else guid, PLAYER_ID))
    print("len=%d B  hex=%s" % (len(body), body.hex()))
    print("out=%s" % out)
    if do_verify:
        verify(body.hex())
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
