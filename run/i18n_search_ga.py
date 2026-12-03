# -*- coding: utf-8 -*-
"""只读：在 GameAssembly.dll 里搜 UnityCN / decrypt key 相关 ASCII 字符串，定位调用点候选。"""
import pathlib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

P = pathlib.Path(r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\GameAssembly.dll")
raw = P.read_bytes()
print("size=%d" % len(raw))
NEEDLES = [
    b"SetAssetBundleDecryptKey",
    b"AssetBundleDecryptKey",
    b"assetBundleDecryptKey",
    b"UnityCN",
    b"DecryptKey",
    b"decryptKey",
    b"SetAssetBundleDecryptKeyInternal",
]
for nd in NEEDLES:
    idxs = []
    i = 0
    while True:
        j = raw.find(nd, i)
        if j < 0:
            break
        idxs.append(j)
        i = j + 1
        if len(idxs) >= 10:
            break
    print("%-34s hits=%d %s" % (nd.decode(), len(idxs), idxs[:6]))
