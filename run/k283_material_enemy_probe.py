"""k283_material_enemy_probe.py — 日常委托（dungeon_material 三档）副本场景的刷怪面静态体检。

用法：py-run workspace:azupro/raw/azupro/run/k283_material_enemy_probe.py [--all] [--tag 1|2|3]
判据：逐个 material 行输出「dungeonId → city → dungeon_scene.mapId → worldmap 里 objectType=50 的组数」，
      末尾给汇总「无怪组 / 有怪组但 enemyList 空」的行数。tag 见 dungeon_material_tag（1 基础材料 / 2 首领挑战 / 3 武备获取）。
"""
import io
import json
import os
import sys
from collections import Counter

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

BASE = "D:/Mau/WorkSpace/azupro/raw/azupro/tables/Tables"
_cache = {}


def load(name):
    if name in _cache:
        return _cache[name]
    p = os.path.join(BASE, name + ".json")
    if not os.path.exists(p):
        _cache[name] = None
        return None
    with open(p, "r", encoding="utf-8") as f:
        _cache[name] = json.load(f)
    return _cache[name]


def by_id(rows):
    return {r["id"]: r for r in rows if isinstance(r.get("id"), int)}


def main(argv):
    only_tag = None
    if "--tag" in argv:
        only_tag = int(argv[argv.index("--tag") + 1])
    show_all = "--all" in argv

    material = load("dungeon_material") or []
    dungeon = by_id(load("dungeon") or [])
    scene = by_id(load("dungeon_scene") or [])
    city = by_id(load("world_city") or [])
    chest = load("stamina_chest_drop") or []
    spawner = by_id(load("world_spawner") or [])

    # material.type → tag：tag 1 基础材料 / 2 首领挑战 / 3 武备获取（按 type 前缀分组）
    types = Counter(r.get("type") for r in material)
    print("material rows=%d  type 分布=%s" % (len(material), types.most_common(12)))

    rows = []
    for m in material:
        if only_tag is not None:
            t = int(m.get("type") or 0)
            # tag 1/2/3 与 type 的映射由 dungeon_material_tag.bg/排序推断，这里只做粗筛
            if only_tag in (1, 2, 3) and (t // 100) != only_tag:
                if not (only_tag == 1 and t // 100 == 1) and not (only_tag == 2 and t // 100 == 2) and not (
                    only_tag == 3 and t // 100 == 3
                ):
                    pass
        d = dungeon.get(m.get("dungeonId"))
        if not d:
            rows.append((m, d, None, None, None, []))
            continue
        boxes = [c for c in chest if str(c.get("worldFilter")) == "4|%s" % d["id"]]
        c = by_id(boxes)[boxes[0]["worldmapcityid"]] if boxes and boxes[0].get("worldmapcityid") in by_id(boxes) else None
        if c is None and boxes:
            c = city.get(boxes[0].get("worldmapcityid"))
        sc = scene.get(c["id"]) if c else None
        map_id = sc.get("mapId") if sc else None
        groups = []
        wm = load("worldmap_%s" % map_id) if map_id is not None else None
        if wm:
            for row in wm:
                sp = spawner.get(row.get("spawnerId"))
                if sp and sp.get("objectType") == 50:
                    grp = load("world_enemy_group")
                    g = by_id(grp or []).get(row.get("expandId"))
                    packs = [p for p in str((g or {}).get("enemyList") or "").split("|") if p]
                    groups.append((row.get("id"), row.get("expandId"), len(packs), (g or {}).get("battleFsmType")))
        rows.append((m, d, c, sc, map_id, groups))

    zero = [r for r in rows if r[5] is not None and len(r[5]) == 0]
    empty = [r for r in rows if r[5] and all(g[2] == 0 for g in r[5])]
    nomap = [r for r in rows if r[4] is None]
    print("汇总：rows=%d  map 无 scene/无 map=%d  有 map 但 objectType=50 组数=0 的行=%d  组全空 enemyList=%d"
          % (len(rows), len(nomap), len(zero), len(empty)))

    print("\n-- 逐行（%s）--" % ("全部" if show_all else "前 40"))
    for m, d, c, sc, map_id, groups in rows[: (len(rows) if show_all else 40)]:
        print(
            "m=%-6s type=%-4s diff=%-2s name=%-10s dungeon=%-6s sysType=%-3s enemy=%-14s waveSrc=%-2s city=%-5s map=%-5s groups=%d %s"
            % (
                m.get("id"),
                m.get("type"),
                m.get("diff"),
                str(m.get("name"))[:10],
                m.get("dungeonId"),
                (d or {}).get("dungeonSystemType"),
                str((d or {}).get("enemy"))[:14],
                (sc or {}).get("enemyWaveSource"),
                (c or {}).get("id"),
                map_id,
                len(groups),
                [g[:3] for g in groups][:4],
            )
        )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
