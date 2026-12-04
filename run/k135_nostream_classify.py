# -*- coding: utf-8 -*-
"""raw_nostreaming_package：XOR0x40 后按内容分类（Lua / JSON / 其它），统计并抽样其它类。

用法：py-run k135_nostream_classify.py
"""
import os
import sys
from collections import Counter

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res\raw_nostreaming_package"

cat = Counter()
others = []
for f in sorted(os.listdir(BASE)):
    if not f.endswith(".r"):
        continue
    p = os.path.join(BASE, f)
    data = open(p, "rb").read()
    x = bytes(c ^ 0x40 for c in data)
    if b".lua" in x or b"Lua" in x or x[:3] == b"\x1bLJ":
        cat["lua"] += 1
    elif x[:1] in (b"{", b"["):
        cat["json"] += 1
    else:
        cat["other"] += 1
        if len(others) < 15:
            others.append((f, len(data), x[:32]))

print("categories:", dict(cat), flush=True)
for f, sz, head in others:
    pr = "".join(chr(c) if 32 <= c < 127 else "." for c in head)
    print("  other %-28s %8d %s |%s|" % (f, sz, head.hex(" "), pr), flush=True)
