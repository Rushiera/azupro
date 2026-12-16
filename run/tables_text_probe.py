# -*- coding: utf-8 -*-
import json, os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
root = r"D:\Mau\WorkSpace\azupro\raw\azupro\tables\Tables"
for name in ["origin_text", "origin_text_common", "words", "task_text"]:
    p = os.path.join(root, name + ".json")
    if not os.path.exists(p):
        print("missing", name); continue
    d = json.load(open(p, encoding="utf-8"))
    print("##", name, len(d), "keys:", list(d[0].keys())[:12] if d else None)
    print("   row0:", json.dumps(d[0], ensure_ascii=False)[:300] if d else None)
    hit = None
    for row in d:
        for v in row.values():
            if str(v) == "4337921263927808":
                hit = row; break
        if hit: break
    print("   hit 4337921263927808:", json.dumps(hit, ensure_ascii=False)[:300] if hit else None)
