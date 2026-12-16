"""tbl_enemy_group.py — 查 world_enemy_group 的 canForceKill / battleFsmType 分布 + 关键行。

用法：py-run run/tbl_enemy_group.py [containsText]
判据：输出「总行数 / canForceKill=1 的行数 / battleFsmType 取值分布」，并按需打印行。
"""
import io
import json
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

F = "D:/Mau/WorkSpace/azupro/raw/azupro/tables/Tables/world_enemy_group.json"


def main(argv):
    with open(F, "r", encoding="utf-8") as f:
        rows = json.load(f)
    print("rows=%d" % len(rows))
    keys = sorted({k for r in rows for k in r.keys()})
    print("keys=%s" % ",".join(keys)[:600])
    fk = [r for r in rows if str(r.get("canForceKill")) == "1"]
    print("canForceKill==1 : %d" % len(fk))
    from collections import Counter
    print("battleFsmType top: %s" % Counter(str(r.get("battleFsmType")) for r in rows).most_common(12))
    print("forceKill battleFsmType: %s" % Counter(str(r.get("battleFsmType")) for r in fk).most_common(20))
    for r in fk[:20]:
        print("  id=%s name=%s type=%s fsm=%s"
              % (r.get("id"), str(r.get("name"))[:24], r.get("type"), r.get("battleFsmType")))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
