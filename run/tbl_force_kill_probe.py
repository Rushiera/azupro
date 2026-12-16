"""tbl_force_kill_probe.py — worldmap 里「有战斗 FSM / 可 force kill」的布点 vs story-kill-rules 覆盖。

用法：py-run run/tbl_force_kill_probe.py [mapId=100]
判据：① 列出该图 fsm!=0 或 canForceKill=1 的布点明细 ② 列出 story-kill-rules 覆盖的 battleFsmType
     ③ 差集 = 「客户端当剧情战、服务端没规则」的组 ⇒ 永远打不动
"""
import io
import json
import os
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

T = "D:/Mau/WorkSpace/azupro/raw/azupro/tables/Tables"
RULES = ("D:/Mau/WorkSpace/azupro/raw/azupro/raw/external/LurukaPS-src/LurukaPS-main/"
         "configs/battle-config/story-kill-rules.json")


def load(p):
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f)


def main(argv):
    mid = argv[1] if len(argv) > 1 else "100"
    groups = {g["id"]: g for g in load(os.path.join(T, "world_enemy_group.json"))}
    rows = load(os.path.join(T, "worldmap_%s.json" % mid))

    rules = load(RULES)
    covered = {int(p["battleFsmType"]): p.get("sourceGraph") for p in rules.get("profiles", [])}
    print("story-kill profiles: %d -> %s" % (len(covered), sorted(covered.items())))

    print("\n--- worldmap_%s : fsm!=0 or canForceKill==1 ---" % mid)
    n = 0
    for r in rows:
        if not isinstance(r, dict):
            continue
        eg = r.get("expandId") if "expandId" in r else r.get("enemyGroupId")
        g = groups.get(eg)
        if not g:
            continue
        fsm = int(g.get("battleFsmType") or 0)
        force = str(g.get("canForceKill")) == "1"
        if fsm == 0 and not force:
            continue
        n += 1
        cov = "PROFILE" if fsm in covered else ("NO_PROFILE" if fsm else "fsm0")
        print("  row=%s expandId=%s type=%s fsm=%s force=%s groupType=%s enemyList=%s settle=%s noEscape=%s pos=%s spawner=%s  -> %s"
              % (r.get("id"), eg, g.get("enemyGroupType"), fsm, int(force), g.get("groupType"),
                 g.get("enemyList"), g.get("settleType"), g.get("noEscape"), r.get("position"),
                 r.get("spawnerId"), cov))
    print("total rows with fsm/force = %d" % n)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
