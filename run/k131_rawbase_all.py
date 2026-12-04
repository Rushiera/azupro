# -*- coding: utf-8 -*-
"""raw_base_package 全 16 个文件：大小 / 头 / 原始与 XOR0x40 后可打印占比。

用法：py-run k131_rawbase_all.py
"""
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res\raw_base_package"


def pr(b):
    return 0.0 if not b else sum(1 for c in b if 9 <= c <= 13 or 32 <= c < 127) / len(b)


for f in sorted(os.listdir(BASE)):
    if not f.endswith(".r"):
        continue
    p = os.path.join(BASE, f)
    sz = os.path.getsize(p)
    with open(p, "rb") as fh:
        head = fh.read(4096)
    x = bytes(c ^ 0x40 for c in head)
    prh = "".join(chr(c) if 32 <= c < 127 else "." for c in head[:32])
    print("%12d %-30s %-34s raw=%.2f xor40=%.2f |%s|" % (
        sz, f, head[:16].hex(" "), pr(head), pr(x), prh), flush=True)
