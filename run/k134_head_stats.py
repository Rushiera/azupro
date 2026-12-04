# -*- coding: utf-8 -*-
"""统计 raw_streaming_package 各文件「前 8 字节」的分布（找压缩/容器魔数）。

用法：py-run k134_head_stats.py [包名]
"""
import os
import sys
from collections import Counter

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res"
pkg = sys.argv[1] if len(sys.argv) > 1 else "raw_streaming_package"
d = os.path.join(BASE, pkg)

c = Counter()
sizes = []
for f in os.listdir(d):
    if not f.endswith(".r"):
        continue
    p = os.path.join(d, f)
    with open(p, "rb") as fh:
        head = fh.read(8)
    c[head] += 1
    sizes.append(os.path.getsize(p))

print("pkg=%s files=%d" % (pkg, len(sizes)), flush=True)
for h, n in c.most_common(15):
    print("  %-28s %d" % (h.hex(" "), n), flush=True)
sizes.sort()
print("size: min=%d p50=%d p90=%d max=%d total=%.1f GB" % (
    sizes[0], sizes[len(sizes) // 2], sizes[int(len(sizes) * 0.9)], sizes[-1], sum(sizes) / 1e9), flush=True)
