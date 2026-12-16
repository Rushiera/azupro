# -*- coding: utf-8 -*-
import json, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
b = json.load(open(r"D:\Mau\WorkSpace\azupro\raw\azupro\tables\Tables\world_borthpos.json", encoding="utf-8"))
for row in b:
    if row.get("id") in (70101, 70104, 701001, 70102):
        print(json.dumps(row, ensure_ascii=False)[:300])
