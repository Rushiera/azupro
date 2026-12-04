# -*- coding: utf-8 -*-
"""在 YooAsset 的 PackageManifest / Catalog 里搜目标 asset path，定位它属于哪个 bundle（.r 文件）。

背景：
  `TableMgr.GetMMapStream` 的文件名常量 = "Config/NewTableMMap/table_data.bytes"，
  前缀常量 = "Assets/ResourcesAssets/" ⇒ 目标 asset path 很可能是
      Assets/ResourcesAssets/Config/NewTableMMap/table_data.bytes
  default_package 9,263 个 bundle 名里没有 newtable/mmap ⇒ 需从 manifest 的
  AssetPath→BundleName 映射直接查。

用法：py-run find_asset_bundle.py [关键字...]（缺省 newtablemmap / table_data）
判据：输出命中文件 + 命中偏移 + 周边 UTF-8 串（能看到 asset path 与 bundle 名同现）。
"""
import glob
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data"
KWS = sys.argv[1:] or ["NewTableMMap", "table_data.bytes"]

files = []
for pat in ("**/ManifestFiles/*.bytes", "**/UnpackManifestFiles/*.bytes",
            "**/.res/*/BuildinCatalog.*", "**/.res/*/*.version", "**/.res/*/*.hash"):
    files += glob.glob(os.path.join(ROOT, pat), recursive=True)
files = sorted(set(files))
print("manifest 面文件 %d 个" % len(files), flush=True)
for f in files:
    print("  %10d  %s" % (os.path.getsize(f), os.path.relpath(f, ROOT)), flush=True)

STR = re.compile(rb"[\x20-\x7e]{6,}")


def strings_in(b):
    return [m.group(0).decode("ascii", "replace") for m in STR.finditer(b)]


for kw in KWS:
    k = kw.encode()
    print("\n== 关键字 %r ==" % kw, flush=True)
    for f in files:
        try:
            b = open(f, "rb").read()
        except Exception as e:
            print("  read-err %s %s" % (f, e), flush=True)
            continue
        idxs = []
        st = 0
        while True:
            i = b.find(k, st)
            if i < 0:
                break
            idxs.append(i)
            st = i + 1
            if len(idxs) >= 5:
                break
        if not idxs:
            continue
        print("  HIT %s  n>=%d  at %s" % (os.path.relpath(f, ROOT), len(idxs), idxs), flush=True)
        for i in idxs[:3]:
            lo = max(0, i - 160)
            snippet = strings_in(b[lo:i + 200])
            print("     @%d  %s" % (i, snippet), flush=True)
