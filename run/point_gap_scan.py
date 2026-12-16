# -*- coding: utf-8 -*-
"""point_gap_scan.py — 扫「被客户端当门 / 载具用，但服务端没有放行依据」的出生点（K/R2-1 · #204）。

背景（2026-12-13 实测）：客户端进门 / 上载具发 `9132 CSProtoWorldPoint{point_id}`，服务端
`currentDefaultTransferPoint` 要同时满足三件才认：「`state.world.points` 有」「`world_filter_mark`
有 markType∈{2,44} 的标记」「`worldmap_<map>` 有 objectType∈{21,22} 且 expandId==point.id 的物件」。
房间里那批 type=2/lockPoint=0 的点三件都没有 ⇒ 恒 null ⇒ 回 1024「Point is not unlocked」。

本工具**只读**：列出「type=2 / lockPoint=0 且缺依据」的点，给 `k297_unlock_263_points.py --ids` 用。

用法：
    py-run workspace:azupro/raw/azupro/run/point_gap_scan.py [--all] [--limit 40] [--json out]
    默认只看「缺两件以上」的（最有可能是门 / 载具）；`--all` 连只缺 state 的也列（即只差补点）。
判据：输出 `GAP|…` 每行一个点 + 缺哪几件（p=points / m=filter_mark / w=worldmap）。
"""
import glob
import json
import os
import sqlite3
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

TAB = r"D:\Mau\WorkSpace\azupro\raw\azupro\tables\Tables"
DB = r"D:\Mau\WorkSpace\azupro\raw\azupro\raw\external\LurukaPS-src\LurukaPS-main\data\azur.sqlite"


def load(name):
    p = os.path.join(TAB, name)
    with open(p, encoding="utf-8") as f:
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
    show_all = "--all" in argv
    limit = 40
    if "--limit" in argv:
        limit = int(argv[argv.index("--limit") + 1])
    out_json = None
    if "--json" in argv:
        out_json = argv[argv.index("--json") + 1]

    born = load("world_borthpos.json")
    fm = load("world_filter_mark.json")
    if fm:
        print("KEYS|world_filter_mark|%s" % ",".join(sorted(fm[0].keys())))
    if born:
        print("KEYS|world_borthpos|%s" % ",".join(sorted(born[0].keys())))

    # 标记面：posId + markType
    marks = set()
    for r in fm:
        pos = pick(r, "posId", "pos_id", "pointId", "posID", "id")
        mt = pick(r, "markType", "mark_type", "type")
        if pos is not None and mt is not None and int(mt) in (2, 44):
            marks.add(int(pos))
    print("FILTER_MARK|rows=%d|marks(type 2/44)=%d" % (len(fm), len(marks)))

    # 世界物件面：expandId（objectType 21/22）
    world_expand = set()
    files = glob.glob(os.path.join(TAB, "worldmap_*.json"))
    n_obj = 0
    for fp in files:
        try:
            rows = load(os.path.basename(fp))
        except Exception:
            continue
        for r in rows:
            n_obj += 1
            ot = pick(r, "objectType", "object_type")
            ex = pick(r, "expandId", "expand_id")
            if ex is not None and (ot is None or int(ot) in (21, 22)):
                world_expand.add(int(ex))
    print("WORLDMAP|files=%d|objects=%d|expandIds=%d" % (len(files), n_obj, len(world_expand)))

    # 服务端已解锁点
    have = set()
    try:
        con = sqlite3.connect("file:%s?mode=ro" % DB.replace("\\", "/"), uri=True)
        row = con.execute("select state from players limit 1").fetchone()
        con.close()
        st = json.loads(row[0])
        have = set(int(x) for x in (st.get("world", {}).get("points") or []))
    except Exception as e:
        print("WARN|state_unreadable|%r" % (e,))
    print("STATE|unlocked_points=%d" % len(have))

    cand = []
    for r in born:
        pid = int(pick(r, "id"))
        if int(pick(r, "type") or 0) != 2 or int(pick(r, "lockPoint") or 0) != 0:
            continue
        miss = []
        if pid not in have:
            miss.append("p")
        if pid not in marks:
            miss.append("m")
        if pid not in world_expand:
            miss.append("w")
        if not miss:
            continue
        if not show_all and len(miss) < 2:
            continue
        cand.append({
            "id": pid,
            "cityId": pick(r, "cityId"),
            "name": pick(r, "name"),
            "miss": "".join(miss),
            "pos": pick(r, "position", "pos", "borthPoint"),
        })
    cand.sort(key=lambda x: (str(x["cityId"]), x["id"]))
    print("GAP|count=%d|shown=%d" % (len(cand), min(limit, len(cand))))
    for c in cand[:limit]:
        print("GAP|%d|city=%s|miss=%s|name=%s" % (c["id"], c["cityId"], c["miss"], str(c["name"])[:24]))
    if out_json:
        with open(out_json, "w", encoding="utf-8") as f:
            json.dump(cand, f, ensure_ascii=False, indent=1)
        print("WROTE|%s" % out_json)
    print("HINT|补点 = py-run workspace:tools/CatTemp/k297_unlock_263_points.py --ids <逗号分隔> [--apply]（须先停 node）")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
