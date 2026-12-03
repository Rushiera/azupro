# -*- coding: utf-8 -*-
"""只读：在 resources.assets / globalgamemanagers.assets 原始字节里搜 key 相关字符串（快）。"""
import pathlib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = pathlib.Path(r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data")
FILES = ["resources.assets", "globalgamemanagers.assets", "globalgamemanagers", "sharedassets0.assets"]
NEEDLES = [b"YooAssetSettings", b"AzurSettings", b"DecryptKey", b"decryptKey", b"BundleKey", b"UnityCN",
           b"SetAssetBundleDecryptKey", b"AssetBundleDecryptKey", b"FileOffset"]
for fn in FILES:
    p = BASE / fn
    if not p.exists():
        print("%s: missing" % fn)
        continue
    raw = p.read_bytes()
    print("== %s (%d B) ==" % (fn, len(raw)))
    for nd in NEEDLES:
        idxs = []
        i = 0
        while True:
            j = raw.find(nd, i)
            if j < 0:
                break
            idxs.append(j)
            i = j + 1
            if len(idxs) >= 6:
                break
        if idxs:
            print("  %-26s hits=%d %s" % (nd.decode(), len(idxs), idxs[:4]))
