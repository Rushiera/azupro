# -*- coding: utf-8 -*-
"""探针：101010 宿舍睡衣配置 + 104029/104018 出现位置 + spawner 相关表名。"""
import json, os, re, io

T = r"D:\Mau\WorkSpace\azupro\raw\azupro\tables\Tables"
OUT = r"D:\Mau\WorkSpace\azupro\raw\azupro\tools\_out_101010.txt"

with io.open(rf"{T}\home_dorm_scene.json", encoding="utf-8") as f:
    scenes = json.load(f)

lines = []
lines.append(f"home_dorm_scene rows = {len(scenes)}")
for r in scenes:
    if r.get("heroId") in (101010, 101003):
        lines.append("ROW: " + json.dumps(r, ensure_ascii=False, indent=1))

pat = re.compile(r"(?<!\d)(104029|104018)(?!\d)")
hits = []
for name in sorted(os.listdir(T)):
    if not name.endswith(".json"):
        continue
    p = os.path.join(T, name)
    try:
        with io.open(p, encoding="utf-8", errors="replace") as f:
            for i, line in enumerate(f, 1):
                if pat.search(line):
                    hits.append((name, i, line.strip()[:150]))
    except Exception as e:
        lines.append(f"ERR {name}: {e}")

lines.append(f"\n=== 104029/104018 命中 = {len(hits)}")
for h in hits[:120]:
    lines.append(f"{h[0]}:{h[1]}: {h[2]}")

lines.append("\n=== 表名含 spawner/unit ===")
for name in sorted(os.listdir(T)):
    if re.search(r"(spawn|unit)", name, re.I):
        lines.append(" " + name)

with io.open(OUT, "w", encoding="utf-8") as o:
    o.write("\n".join(lines))
print("hits", len(hits))
