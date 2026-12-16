# -*- coding: utf-8 -*-
import json, os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
root = r"D:\Mau\WorkSpace\azupro\raw\azupro\tables\Tables"
g = json.load(open(os.path.join(root, "game.json"), encoding="utf-8"))
for row in g:
    if row.get("title") in ("HOME_ID", "ENGAGE_SPEED", "WATER_MASK_IS_MASK_OPEN"):
        print("game:", json.dumps(row, ensure_ascii=False)[:400])
b = json.load(open(os.path.join(root, "world_borthpos.json"), encoding="utf-8"))
for row in b[:2]:
    print("borth:", json.dumps(row, ensure_ascii=False)[:400])
w = json.load(open(os.path.join(root, "abbys_buff.json"), encoding="utf-8"))
print("abbys keys:", list(w[0].keys()))
print("abbys row0:", json.dumps(w[0], ensure_ascii=False)[:500])
