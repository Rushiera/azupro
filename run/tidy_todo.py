# -*- coding: utf-8 -*-
"""收工 D-10：把 todo 里已核销（删除线）的行移出表，保留未完成项。"""
PATH = r"D:\Mau\CatCatBigParty\Project\azupro\todo.md"

lines = open(PATH, "r", encoding="utf-8").read().splitlines(keepends=True)
kept, dropped = [], []
for ln in lines:
    s = ln.lstrip()
    if s.startswith("| ~~"):
        dropped.append(s[:80])
    elif s.startswith("| ~~") or "~~" in s and s.startswith("|"):
        dropped.append(s[:80])
    else:
        kept.append(ln)
open(PATH, "w", encoding="utf-8").write("".join(kept))
print("kept=%d dropped=%d" % (len(kept), len(dropped)))
for d in dropped:
    print("  -", d)
