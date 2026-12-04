# -*- coding: utf-8 -*-
"""看五个 .res 包里文件的首字节形态（UnityFS / 明文 / 其它）与体积分布。

用法：py-run k108_pkg_magic.py [每包抽样数]
判据：UnityFS 前缀 = 资源包；其它 = 原文件（raw）或有额外头。
"""
import os
import sys
from collections import Counter

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res"
N = int(sys.argv[1]) if len(sys.argv) > 1 else 8

for pkg in sorted(os.listdir(BASE)):
    d = os.path.join(BASE, pkg)
    if not os.path.isdir(d):
        continue
    files = sorted(os.listdir(d))
    rs = [f for f in files if f.endswith(".r")]
    print("\n== %s  total=%d  .r=%d" % (pkg, len(files), len(rs)), flush=True)
    step = max(1, len(rs) // N)
    for f in rs[::step][:N]:
        p = os.path.join(d, f)
        with open(p, "rb") as fh:
            head = fh.read(16)
        print("   %-30s %10d  %r" % (f, os.path.getsize(p), head), flush=True)
    other = [f for f in files if not f.endswith(".r")]
    print("   non-.r: %s" % other[:8], flush=True)
