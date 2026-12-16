# -*- coding: utf-8 -*-
import json, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
h = json.load(open(r"D:\Mau\WorkSpace\azupro\raw\azupro\tables\Tables\hero.json", encoding="utf-8"))
for row in h:
    if row.get("id") == 101003:
        print({k: row[k] for k in row if k.endswith("_id") or k in ("id", "name", "englishName", "dec")})
        break
