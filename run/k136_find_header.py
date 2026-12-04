# -*- coding: utf-8 -*-
"""在某个包里统计「以指定 8 字节开头」的文件（默认 01 00 00 00 10 10 00 00）。

用法：py-run k136_find_header.py <包名> [hex8]
"""
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res"
pkg = sys.argv[1]
hx = sys.argv[2] if len(sys.argv) > 2 else "0100000010100000"
head = bytes.fromhex(hx)
d = os.path.join(BASE, pkg)
n = 0
for f in os.listdir(d):
    if not f.endswith(".r"):
        continue
    p = os.path.join(d, f)
    with open(p, "rb") as fh:
        h = fh.read(8)
    if h == head:
        n += 1
        print("  %s %d" % (f, os.path.getsize(p)), flush=True)
print("pkg=%s head=%s count=%d" % (pkg, head.hex(), n), flush=True)
