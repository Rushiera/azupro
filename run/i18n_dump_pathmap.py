# -*- coding: utf-8 -*-
"""只读：打印 txt_buildInAssetPathMap 的 ResourcesLang 子树 + 关键资源条目所在语言。"""
import io
import pathlib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import UnityPy

P = pathlib.Path(r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\resources.assets")
env = UnityPy.load(io.BytesIO(P.read_bytes()))
texts = {}
for obj in env.objects:
    if obj.type.name != "TextAsset":
        continue
    d = obj.read()
    texts[d.m_Name] = d.m_Script

mp = texts["txt_buildInAssetPathMap"]
lines = mp.splitlines()
print("total_lines=%d" % len(lines))
try:
    i = lines.index("ResourcesLang")
except ValueError:
    i = mp.find("ResourcesLang")
    print("ResourcesLang at char", i)
    i = 0

print("== ResourcesLang subtree (first 140 lines from index) ==")
for k, ln in enumerate(lines[i:i + 140]):
    print("%4d %s" % (k, ln))

print("\n== occurrences ==")
for kw in ("ast_staticTextKeyConfig", "Login.spriteatlas", "/cht/", "/chs/", "/jp/", "/en/", "/kr/"):
    print("  %-26s count=%d" % (kw, mp.count(kw)))
