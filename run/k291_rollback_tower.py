# -*- coding: utf-8 -*-
"""k291_rollback_tower.py — 把角色与任务整体回滚到「进副本之前」（只读→备份→写回）。

为什么：剧情链任务与客户端进度对不齐时，逐条修成本高；整体回到确定的安全点
（家园 701 / 主观景点），让这条链重新从入口走一次，是可复现的起点。

用法（**必须先停 LurukaPS**）：
  py-run workspace:azupro/raw/azupro/run/k291_rollback_tower.py --to-map 701 --to-point 70101 \
        --px 34 --py 9961 --pz 8003 --drop 104006,104007,104011,104012 \
        [--clear-map 6228] [--apply]

判据：打印 tasks 前后对照、world 前后对照、清理的 worldObjects 条数；未 --apply 只 dry-run。
"""
import json
import os
import shutil
import sqlite3
import sys
import time

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DB = r"D:/Mau/WorkSpace/azupro/raw/azupro/raw/external/LurukaPS-src/LurukaPS-main/data/azur.sqlite"


def brief(tasks):
    return [[t["task_id"], [n["node_id"] for n in t.get("nodes", [])], len(t.get("finish_nodes", []))] for t in tasks]


def main(argv):
    to_map = to_point = None
    px = py = pz = 0
    drop = []
    clear_map = None
    apply = False
    i = 1
    while i < len(argv):
        a = argv[i]
        if a == "--to-map":
            to_map = int(argv[i + 1]); i += 2
        elif a == "--to-point":
            to_point = int(argv[i + 1]); i += 2
        elif a == "--px":
            px = int(argv[i + 1]); i += 2
        elif a == "--py":
            py = int(argv[i + 1]); i += 2
        elif a == "--pz":
            pz = int(argv[i + 1]); i += 2
        elif a == "--drop":
            drop = [int(x) for x in argv[i + 1].split(",") if x]; i += 2
        elif a == "--clear-map":
            clear_map = int(argv[i + 1]); i += 2
        elif a == "--apply":
            apply = True; i += 1
        else:
            i += 1
    if to_map is None:
        print("ERR|USAGE|--to-map <id> [--to-point p] [--px X --py Y --pz Z] [--drop a,b] [--clear-map m] [--apply]")
        return 2

    con = sqlite3.connect(DB)
    row = con.execute("select state, revision from players limit 1").fetchone()
    state = json.loads(row[0])
    revision = row[1]

    print("before tasks = %s" % json.dumps(brief(state.get("tasks") or [])))
    print("before world = %s" % json.dumps({k: state["world"].get(k) for k in ("map_id", "point_id", "pos")}))

    tasks = state.get("tasks") or []
    state["tasks"] = [t for t in tasks if t["task_id"] not in drop]
    world = state.setdefault("world", {})
    world["map_id"] = to_map
    if to_point is not None:
        world["point_id"] = to_point
    if px or py or pz:
        world["pos"] = {"x": px, "y": py, "z": pz}
    world["client_loaded"] = False
    world.pop("map_load_finished", None)
    for key in ("storyCampaign",):
        state.pop(key, None)

    removed = 0
    if clear_map is not None:
        objs = state.get("worldObjects") or {}
        prefix = f"{clear_map}:"
        keep = {k: v for k, v in objs.items() if not k.startswith(prefix)}
        removed = len(objs) - len(keep)
        state["worldObjects"] = keep

    print("after  tasks = %s" % json.dumps(brief(state["tasks"])))
    print("after  world = %s" % json.dumps({k: state["world"].get(k) for k in ("map_id", "point_id", "pos")}))
    print("worldObjects cleared = %d (map %s)" % (removed, clear_map))

    if not apply:
        print("DRY|not written")
        return 0

    bak = DB + ".bak-rollback-" + time.strftime("%Y%m%d-%H%M%S")
    shutil.copyfile(DB, bak)
    con.execute("update players set state=?, revision=?, updated_at=?",
                (json.dumps(state, ensure_ascii=False), revision + 1, int(time.time() * 1000)))
    con.commit()
    con.close()
    print("APPLIED|backup=%s|revision=%d" % (os.path.basename(bak), revision + 1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
