# -*- coding: utf-8 -*-
"""在 YooAsset 包清单里按关键词搜可打印串（确认资源路径是否明文 / 什么编码）。

用法：py-run k111_manifest_scan.py Assets .bytes prefab
"""
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

MAN = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res\default_package\0release_default_package_3075915.bytes"

with open(MAN, "rb") as f:
    data = f.read()

print("size=%d" % len(data), flush=True)

kws = [a.encode() for a in sys.argv[1:]] or [b"Assets"]
for kw in kws:
    n = data.count(kw)
    print("\n== %r count=%d" % (kw, n), flush=True)
    i, shown = 0, 0
    while shown < 8:
        j = data.find(kw, i)
        if j < 0:
            break
        seg = data[max(0, j - 40):j + 80]
        pr = "".join(chr(c) if 32 <= c < 127 else "." for c in seg)
        print("  @%d |%s|" % (j, pr), flush=True)
        i, shown = j + 1, shown + 1

# 可打印串里含 '/' 的样本（像路径的）
runs = [m for m in re.finditer(rb"[\x20-\x7e]{8,200}", data)]
print("\nruns8+ =%d" % len(runs), flush=True)
like = [m for m in runs if b"/" in m.group() or b"\\" in m.group()]
print("runs_like_path=%d" % len(like), flush=True)
for m in like[:15]:
    print("  @%d %r" % (m.start(), m.group()[:90]), flush=True)
