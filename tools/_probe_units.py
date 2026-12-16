# -*- coding: utf-8 -*-
"""探针：world_spawner / unit 表里 104018 104029 104030 104031 的记录（非空字段）。"""
import json, io

T = r"D:\Mau\WorkSpace\azupro\raw\azupro\tables\Tables"
OUT = r"D:\Mau\WorkSpace\azupro\raw\azupro\tools\_out_units.txt"
IDS = {104018, 104029, 104030, 104031}

lines = []


def dump(tbl, key_candidates):
    with io.open(rf"{T}\{tbl}.json", encoding="utf-8") as f:
        rows = json.load(f)
    lines.append(f"\n===== {tbl} rows={len(rows)} keys={list(rows[0].keys())}")
    for r in rows:
        for k in key_candidates:
            if r.get(k) in IDS:
                nn = {kk: vv for kk, vv in r.items() if vv not in ("", None, 0) or kk in ("id",)}
                lines.append(f"-- {tbl} {k}={r.get(k)}: " + json.dumps(nn, ensure_ascii=False)[:1200])
                break


dump("world_spawner", ["id", "resourceId"])
dump("unit", ["id"])
dump("unit_property", ["id"])

with io.open(OUT, "w", encoding="utf-8") as o:
    o.write("\n".join(lines))
print("ok")
