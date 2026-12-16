"""tbl_map_boss.py — 按场景关键词定位地图，列出该图布点的敌群属性（能否 force kill / fsm）。

用法：py-run run/tbl_map_boss.py forestfield
判据：输出 world_city 命中行 + 该 map 的 worldmap 布点里 enemyGroupType/canForceKill/battleFsmType 分布 + boss 级布点明细。
"""
import glob
import io
import json
import os
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

T = "D:/Mau/WorkSpace/azupro/raw/azupro/tables/Tables"


def load(n):
    with open(os.path.join(T, n), "r", encoding="utf-8") as f:
        return json.load(f)


def main(argv):
    kw = argv[1] if len(argv) > 1 else "forestfield"
    cities = load("world_city.json")
    hit = [c for c in cities if kw in str(c.get("artScene", "")) or kw in str(c.get("city", ""))]
    print("cities matching %r: %d" % (kw, len(hit)))
    groups = {g["id"]: g for g in load("world_enemy_group.json")}
    for c in hit[:6]:
        mid = c.get("id")
        print("  city id=%s city=%s type=%s art=%s" % (mid, c.get("city"), c.get("type"), c.get("artScene")))
        p = os.path.join(T, "worldmap_%s.json" % mid)
        if not os.path.isfile(p):
            print("    (no worldmap_%s.json)" % mid)
            continue
        rows = load("worldmap_%s.json" % mid)
        print("    spawn rows=%d" % len(rows))
        from collections import Counter
        cnt = Counter()
        bossish = []
        for r in rows:
            if not isinstance(r, dict):
                continue
            eg = r.get("expandId") if "expandId" in r else r.get("enemyGroupId")
            g = groups.get(eg)
            key = "noGroup" if not g else "fsm=%s,force=%s,type=%s" % (
                g.get("battleFsmType"), g.get("canForceKill"), g.get("enemyGroupType"))
            cnt[key] += 1
            if g and (str(g.get("canForceKill")) == "1" or str(g.get("battleFsmType")) not in ("0", "None")
                      or str(g.get("enemyGroupType")) == "3"):
                bossish.append((r.get("id"), eg, g, r.get("position"), r.get("spawnerId")))
        for k, v in cnt.most_common(10):
            print("      %-46s x%d" % (k, v))
        for r in bossish[:12]:
            print("      BOSSish id=%s expandId=%s fsm=%s force=%s type=%s pos=%s spawner=%s"
                  % (r[0], r[1], r[2].get("battleFsmType"), r[2].get("canForceKill"),
                     r[2].get("enemyGroupType"), r[3], r[4]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
