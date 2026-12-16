# -*- coding: utf-8 -*-
"""把 resources.assets 里的 txt_buildInAssetPathMap 落盘（只读）。

用途：这张表是「逻辑资源路径 → bundle/文件」的目录树；用它定位 TD 表类 bundle，
比逐个 UnityPy.load 9,263 个 .r 便宜两个数量级。
"""
import sys

import UnityPy

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"
P = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\resources.assets"
OUT = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\buildin_pathmap.txt"

env = UnityPy.load(P)
n = 0
for obj in env.objects:
    if obj.type.name != "TextAsset":
        continue
    d = obj.read()
    if d.m_Name == "txt_buildInAssetPathMap":
        s = d.m_Script
        with open(OUT, "w", encoding="utf-8") as f:
            f.write(s)
        print("written %s chars=%d lines=%d" % (OUT, len(s), s.count("\n") + 1))
        n += 1
if n == 0:
    print("NOT FOUND")
