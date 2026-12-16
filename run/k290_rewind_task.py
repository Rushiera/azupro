# -*- coding: utf-8 -*-
"""k290_rewind_task.py — 把某个任务回退到指定节点（只读→备份→写回），并把场景物件清干净。

为什么：客户端按自己的进度推进任务，服务端接上的任务只有起始节点（或落后很多），
两边节点不同步时剧情永远不推进。把服务端任务状态对齐到「客户端所在节点」，
再让客户端重走一次，是唯一能复现并观察整条链的起点。

用法（**必须先停 LurukaPS**，否则会被内存态覆盖）：
  py-run workspace:azupro/raw/azupro/run/k290_rewind_task.py --task 104006 --node 7 [--map 6228] [--drop 104007,104011,104012] [--apply]

判据：打印 tasks 前后对照（task_id / nodes / finish_nodes 数），以及清理掉的 worldObjects 条数。
未加 --apply 时只 dry-run。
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


def main(argv):
    task_id = None
    node_id = None
    map_id = None
    drop = []
    apply = False
    i = 1
    while i < len(argv):
        a = argv[i]
        if a == "--task":
            task_id = int(argv[i + 1]); i += 2
        elif a == "--node":
            node_id = int(argv[i + 1]); i += 2
        elif a == "--map":
            map_id = int(argv[i + 1]); i += 2
        elif a == "--drop":
            drop = [int(x) for x in argv[i + 1].split(",") if x]; i += 2
        elif a == "--apply":
            apply = True; i += 1
        else:
            i += 1
    if task_id is None or node_id is None:
        print("ERR|USAGE|--task <id> --node <nodeId> [--map <id>] [--drop a,b] [--apply]")
        return 2

    con = sqlite3.connect(DB)
    row = con.execute("select state, revision from players limit 1").fetchone()
    state = json.loads(row[0])
    revision = row[1]
    tasks = state.get("tasks") or []
    print("before tasks = %s" % json.dumps([[t["task_id"], [n["node_id"] for n in t.get("nodes", [])], len(t.get("finish_nodes", []))] for t in tasks]))

    kept = [t for t in tasks if t["task_id"] != task_id and t["task_id"] not in drop]
    now = int(time.time())
    kept.append({
        "task_id": task_id,
        "nodes": [{"node_id": node_id, "node_values": [0], "client_before": True, "client_cond_after": [False]}],
        "finish_nodes": [1, 2, 3, 4, 5, 6],
        "reward_nodes": [],
        "client_trace": False,
        "start_time": now,
    })
    state["tasks"] = kept

    removed = 0
    if map_id is not None:
        objs = state.get("worldObjects") or {}
        prefix = f"{map_id}:"
        keep_objs = {k: v for k, v in objs.items() if not k.startswith(prefix)}
        removed = len(objs) - len(keep_objs)
        state["worldObjects"] = keep_objs

    print("after  tasks = %s" % json.dumps([[t["task_id"], [n["node_id"] for n in t.get("nodes", [])], len(t.get("finish_nodes", []))] for t in state["tasks"]]))
    print("worldObjects cleared = %d (map %s)" % (removed, map_id))

    if not apply:
        print("DRY|not written")
        return 0

    bak = DB + ".bak-rewind-" + time.strftime("%Y%m%d-%H%M%S")
    shutil.copyfile(DB, bak)
    con.execute("update players set state=?, revision=?, updated_at=?",
                (json.dumps(state, ensure_ascii=False), revision + 1, int(time.time() * 1000)))
    con.commit()
    con.close()
    print("APPLIED|backup=%s|revision=%d" % (os.path.basename(bak), revision + 1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
