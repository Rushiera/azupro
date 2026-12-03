# -*- coding: utf-8 -*-
"""只读：看 globalgamemanagers.assets 里 YooAssetSettings 字符串的上下文（类名 or 实例数据）。"""
import pathlib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

P = pathlib.Path(r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\globalgamemanagers.assets")
raw = P.read_bytes()
print("size=%d" % len(raw))
for off in (1138836, 1138880, 1445468, 1445508, 2313628):
    seg = raw[max(0, off - 80):off + 120]
    print("== off=%d" % off)
    print("   hex:", seg.hex())
    print("   asc:", "".join(chr(c) if 32 <= c < 127 else "." for c in seg))
