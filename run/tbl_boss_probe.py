"""tbl_boss_probe.py — 找「剧情 boss（battleFsmType=102）」的敌群与布点，附 canForceKill 清单。

用法：py-run run/tbl_boss_probe.py [fsm=102]
判据：输出该 fsm 的 world_enemy_group 行全字段 + 所有 worldmap_* 里 expandId 指向它的布点。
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
    fsm = argv[1] if len(argv) > 1 else "102"
    groups = load("world_enemy_group.json")
    hit = [g for g in groups if str(g.get("battleFsmType")) == str(fsm)]
    print("fsm=%s groups=%d" % (fsm, len(hit)))
    for g in hit:
        print("  group id=%s canForceKill=%s enemyGroupType=%s settleType=%s noEscape=%s timeLimit=%s"
              % (g.get("id"), g.get("canForceKill"), g.get("enemyGroupType"), g.get("settleType"),
                 g.get("noEscape"), g.get("timeLimit")))
        for k in ("enemyList", "worldFsm", "battleStartTimeline", "battleEndTimeline"):
            v = g.get(k)
            if v not in (None, "", []):
                print("      %s = %s" % (k, str(v)[:300]))
    ids = {g.get("id") for g in hit}
    print("--- spawn points referencing these groups ---")
    for p in sorted(glob.glob(os.path.join(T, "worldmap_*.json"))):
        try:
            rows = json.load(open(p, encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(rows, list):
            continue
        name = os.path.basename(p)[:-5]
        for r in rows:
            if not isinstance(r, dict):
                continue
            eg = r.get("expandId") if "expandId" in r else r.get("enemyGroupId")
            if eg in ids:
                print("  %-22s id=%s expandId=%s pos=%s spawnerId=%s appearCond=%s"
                      % (name, r.get("id"), eg, r.get("position"), r.get("spawnerId"), r.get("appearCond")))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
