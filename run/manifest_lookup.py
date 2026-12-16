# -*- coding: utf-8 -*-
"""在 YooAsset PackageManifest（ManifestFiles/*.bytes）里定位目标 asset 与它所属的 bundle。

已知：
  TableMgr.GetMMapStream 的路径常量 = "Config/NewTableMMap/table_data.bytes"，
  前缀常量 = "Assets/ResourcesAssets/"。
  default_package 的 9,263 个 bundle 名里没有 newtable/mmap ⇒ 必须从 manifest 查映射。

用法：py-run manifest_lookup.py [关键字...]
产物：run/manifest_strings.txt（manifest 里全部 ASCII 串，可 grep）
判据：命中处能看到 asset path 与其相邻的 bundle 名。
"""
import glob
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\.res"
KWS = sys.argv[1:] or ["NewTableMMap", "table_data", "Config/Table"]
STR = re.compile(rb"[\x20-\x7e]{5,}")
OUT = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\manifest_strings.txt"

files = sorted(glob.glob(os.path.join(ROOT, "*_package", "ManifestFiles", "*.bytes")))
print("manifests=%d" % len(files), flush=True)
for f in files:
    print("   %10d %s" % (os.path.getsize(f), f.replace(ROOT, ".")), flush=True)

with open(OUT, "w", encoding="utf-8") as o:
    for f in files:
        b = open(f, "rb").read()
        tag = os.path.basename(os.path.dirname(os.path.dirname(f)))
        strs = [m.group(0).decode("ascii", "replace") for m in STR.finditer(b)]
        o.write("# ==== %s  %d B  strings=%d ====\n" % (tag, len(b), len(strs)))
        for s in strs:
            o.write(s + "\n")
print("strings dumped -> %s" % OUT, flush=True)

for kw in KWS:
    k = kw.encode()
    print("\n== %r ==" % kw, flush=True)
    for f in files:
        b = open(f, "rb").read()
        tag = os.path.basename(os.path.dirname(os.path.dirname(f)))
        i = b.find(k)
        if i < 0:
            continue
        hits = 0
        while i >= 0 and hits < 3:
            lo = max(0, i - 120)
            seg = b[lo:i + 160]
            shown = " | ".join(m.group(0).decode("ascii", "replace") for m in STR.finditer(seg))
            print("  [%s] @%d  %s" % (tag, i, shown), flush=True)
            hits += 1
            i = b.find(k, i + 1)
