# -*- coding: utf-8 -*-
import json, os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
root = r"D:\Mau\WorkSpace\azupro\raw\azupro\tables\Tables"
needle = "4337921263927808"
needle2 = "4337925558895360"
hits = []
for f in os.listdir(root):
    if not f.endswith(".json"): continue
    p = os.path.join(root, f)
    try:
        s = open(p, encoding="utf-8").read()
    except Exception:
        continue
    if needle in s or needle2 in s:
        hits.append((f, needle in s, needle2 in s))
print("hits:", hits[:20], "total", len(hits))
# where in community does 4337921263927808 appear inside abbys_buff? print raw excerpt
s = open(os.path.join(root, "abbys_buff.json"), encoding="utf-8").read()
i = s.find(needle)
print("excerpt:", s[max(0,i-200):i+200] if i >= 0 else None)
