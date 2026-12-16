# -*- coding: utf-8 -*-
import json, os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ours = r"D:\Mau\WorkSpace\azupro\raw\azupro\tables_self_probe\Tables"
comm = r"D:\Mau\WorkSpace\azupro\raw\azupro\tables\Tables"

for n in ["scene_mode", "game", "world_borthpos", "hero", "common_item"]:
    o = json.load(open(os.path.join(ours, n + ".json"), encoding="utf-8"))
    c = json.load(open(os.path.join(comm, n + ".json"), encoding="utf-8"))
    print("##", n, "ours", len(o), "comm", len(c))
    # index by first column
    keys = list(o[0].keys()) if o else []
    print("   cols ours:", keys[:8], "comm extra:", [k for k in c[0].keys() if k not in keys][:8])
    cmap = {}
    for r in c:
        cmap[str(r.get("id", r.get("title")))] = r
    same = miss = diff = 0
    samples = []
    for r in o:
        k = str(r.get("id", r.get("title")))
        cr = cmap.get(k)
        if cr is None:
            miss += 1; continue
        ok = True
        for col, v in r.items():
            if col in cr and cr[col] != v and not isinstance(v, (list, dict)):
                # maybe localized text column: compare with comm's <col>_id
                cid = cr.get(col + "_id")
                if cid is not None and str(cid) == str(v):
                    continue
                ok = False
                if len(samples) < 0 or len(samples) < 5:
                    samples.append((k, col, str(v)[:40], str(cr[col])[:40]))
        if ok: same += 1
        else: diff += 1
    print("   shared=%d same=%d diff=%d missing_in_comm=%d" % (same + diff, same, diff, miss))
    for s in samples[:5]:
        print("     diff", s)
