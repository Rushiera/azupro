# -*- coding: utf-8 -*-
"""point_gap_from_errors.py — 从服务端 `protocol-errors.jsonl` 反查「客户端真的点过、服务端拒了」的点。

为什么（K/R2-1 · #204）：`point_gap_scan.py` 按「三件齐全」静态筛，会得到 442 个候选——里面绝大多数
是野外普通传送点（客户端根本没请求），不可用。唯一可用的信号是**客户端实际发过 `9132` 且被拒**。

用法：
    py-run workspace:azupro/raw/azupro/run/point_gap_from_errors.py [--limit 60] [--json out]
判据：每行一个点 id + 被拒次数 + 缺哪几件（p=state.points / m=world_filter_mark / w=worldmap.expandId）
      + 该点所在 city 与名字；`--json` 落全量（给 `k297 --ids` 用）。
"""
import glob
import json
import os
import sqlite3
import sys
from collections import Counter

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

TAB = r"D:\Mau\WorkSpace\azupro\raw\azupro\tables\Tables"
ERR = r"D:\Mau\WorkSpace\azupro\raw\azupro\raw\external\LurukaPS-src\LurukaPS-main\data\protocol-errors.jsonl"
DB = r"D:\Mau\WorkSpace\azupro\raw\azupro\raw\external\LurukaPS-src\LurukaPS-main\data\azur.sqlite"


def load(name):
    with open(os.path.join(TAB, name), encoding="utf-8") as f:
        d = json.load(f)
    if isinstance(d, dict):
        for k in ("rows", "data", "list"):
            if isinstance(d.get(k), list):
                return d[k]
    return d if isinstance(d, list) else []


def pick(row, *names):
    for n in names:
        if n in row:
            return row[n]
    return None


def main(argv):
    limit = 60
    if "--limit" in argv:
        limit = int(argv[argv.index("--limit") + 1])
    out_json = None
    if "--json" in argv:
        out_json = argv[argv.index("--json") + 1]

    cnt = Counter()
    total = 0
    if os.path.exists(ERR):
        with open(ERR, encoding="utf-8", errors="replace") as f:
            for line in f:
                total += 1
                if "not unlocked" not in line:
                    continue
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                pid = None
                req = r.get("request")
                if isinstance(req, dict):
                    pid = req.get("point_id") or req.get("pointId")
                if pid is None:
                    pid = r.get("point_id")
                if pid is not None:
                    cnt[int(pid)] += 1
    print("ERRORS|lines=%d|point_not_unlocked=%d|distinct_points=%d" % (total, sum(cnt.values()), len(cnt)))

    born = {int(r["id"]): r for r in load("world_borthpos.json")}
    marks = set()
    for r in load("world_filter_mark.json"):
        pos = pick(r, "posId", "pos_id", "pointId", "id")
        mt = pick(r, "markType", "mark_type", "type")
        if pos is not None and mt is not None and int(mt) in (2, 44):
            marks.add(int(pos))
    expand = set()
    for fp in glob.glob(os.path.join(TAB, "worldmap_*.json")):
        try:
            rows = load(os.path.basename(fp))
        except Exception:
            continue
        for r in rows:
            ex = pick(r, "expandId", "expand_id")
            if ex is not None:
                expand.add(int(ex))
    have = set()
    try:
        con = sqlite3.connect("file:%s?mode=ro" % DB.replace("\\", "/"), uri=True)
        st = json.loads(con.execute("select state from players limit 1").fetchone()[0])
        con.close()
        have = set(int(x) for x in (st.get("world", {}).get("points") or []))
    except Exception as e:
        print("WARN|state_unreadable|%r" % (e,))

    rows = []
    for pid, n in cnt.most_common():
        miss = []
        if pid not in have:
            miss.append("p")
        if pid not in marks:
            miss.append("m")
        if pid not in expand:
            miss.append("w")
        b = born.get(pid) or {}
        rows.append({"id": pid, "n": n, "miss": "".join(miss) or "none",
                     "cityId": b.get("cityId"), "type": b.get("type"),
                     "lockPoint": b.get("lockPoint"), "name": b.get("name")})
    print("GAP|distinct=%d|shown=%d" % (len(rows), min(limit, len(rows))))
    for r in rows[:limit]:
        print("GAP|%d|n=%d|miss=%s|city=%s|type=%s|lock=%s|%s"
              % (r["id"], r["n"], r["miss"], r["cityId"], r["type"], r["lockPoint"], str(r["name"])[:20]))
    if out_json:
        with open(out_json, "w", encoding="utf-8") as f:
            json.dump(rows, f, ensure_ascii=False, indent=1)
        print("WROTE|%s" % out_json)
    print("HINT|补点 = py-run workspace:tools/CatTemp/k297_unlock_263_points.py --ids <逗号分隔> [--apply]（须先停 node）")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
