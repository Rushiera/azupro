# -*- coding: utf-8 -*-
import json, sys, re
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
idx = json.load(open(r"D:\Mau\WorkSpace\azupro\raw\azupro\run\k158_index.json", encoding="utf-8"))["entries"]
names = [n for n, o in idx]
hits = [n for n in names if ("text" in n.lower() or "lang" in n.lower() or "origin" in n.lower() or "story" in n.lower() or "word" in n.lower())]
print("total", len(names), "hits", len(hits))
print(hits)
