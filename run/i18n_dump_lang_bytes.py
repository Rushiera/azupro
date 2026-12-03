# -*- coding: utf-8 -*-
"""定位 resources.assets 里 "language" 的原始字节上下文（只读，不改文件）。"""
import pathlib

P = pathlib.Path(r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\resources.assets")
data = P.read_bytes()
needle = b'"language"'
idxs = []
i = 0
while True:
    j = data.find(needle, i)
    if j < 0:
        break
    idxs.append(j)
    i = j + 1
print("size=%d hits=%d" % (len(data), len(idxs)))
for j in idxs[:6]:
    seg = data[max(0, j - 50):j + 110]
    print("--- off=%d" % j)
    print(repr(seg))
