# -*- coding: utf-8 -*-
"""看每个 .res 包里的 `*_package_3075915.{bytes,hash,version}`（YooAsset 包清单三件）。

用法：py-run k109_pkg_manifest.py
判据：能看出是不是明文清单（可搜索 asset path）→ 决定能否拿到「逻辑资源 → bundle」映射。
"""
import glob
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res"

for pkg in sorted(os.listdir(BASE)):
    d = os.path.join(BASE, pkg)
    if not os.path.isdir(d):
        continue
    for pat in ("*_package_*.bytes", "*_package_*.hash", "*_package_*.version"):
        for p in glob.glob(os.path.join(d, pat)):
            sz = os.path.getsize(p)
            with open(p, "rb") as f:
                head = f.read(96)
            printable = "".join(chr(c) if 32 <= c < 127 else "." for c in head)
            print("%-34s %-46s %10d\n    %r\n    |%s|" % (pkg, os.path.basename(p), sz, head, printable), flush=True)
