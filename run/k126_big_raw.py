# -*- coding: utf-8 -*-
"""列 raw_streaming_package 里最大的 N 个文件 + 头 64 字节（找 mmap 表文件）。

用法：py-run k126_big_raw.py [N]
"""
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res\raw_streaming_package"
N = int(sys.argv[1]) if len(sys.argv) > 1 else 15

rows = [(os.path.getsize(os.path.join(BASE, f)), f) for f in os.listdir(BASE) if f.endswith(".r")]
rows.sort(reverse=True)
tot = sum(s for s, _ in rows)
print("files=%d total=%.1f GB" % (len(rows), tot / 1e9), flush=True)
for s, f in rows[:N]:
    with open(os.path.join(BASE, f), "rb") as fh:
        head = fh.read(64)
    pr = "".join(chr(c) if 32 <= c < 127 else "." for c in head)
    print("%12d  %-30s %s |%s|" % (s, f, head[:24].hex(" "), pr), flush=True)
