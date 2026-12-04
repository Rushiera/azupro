# -*- coding: utf-8 -*-
"""dump 一个文件的头 / 可打印串（找容器格式线索）。

用法：py-run k127_strdump.py <包名> <文件名> [串最小长度] [头字节数]
"""
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res"
pkg, name = sys.argv[1], sys.argv[2]
minlen = int(sys.argv[3]) if len(sys.argv) > 3 else 6
headn = int(sys.argv[4]) if len(sys.argv) > 4 else 256

p = os.path.join(BASE, pkg, name)
data = open(p, "rb").read()
print("file=%s size=%d" % (name, len(data)), flush=True)
print("head=%s" % data[:headn].hex(" "), flush=True)
runs = [(m.start(), m.group()) for m in re.finditer(rb"[\x20-\x7e]{%d,}" % minlen, data)]
print("runs(>=%d)=%d" % (minlen, len(runs)), flush=True)
for at, s in runs[:40]:
    print("  @%-8d %r" % (at, s[:100]), flush=True)
