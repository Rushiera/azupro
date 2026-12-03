# -*- coding: utf-8 -*-
"""只读：在 22 个 TextAsset 里搜指定 UI 字符串，判断它来自哪个语言文件；
并统计 builtInLangString 的 chs/cht 列覆盖。"""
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

needles = ["スタートリンク", "接続", "開始"]
for nd in needles:
    print("== needle %r ==" % nd)
    for name, s in texts.items():
        if nd in s:
            i = s.find(nd)
            print("  %-24s hit@%d ctx=%r" % (name, i, s[max(0, i - 40):i + 80]))

csv = texts["builtInLangString"]
lines = [ln for ln in csv.splitlines() if ln.strip()]
print("\n== builtInLangString: lines=%d header=%r ==" % (len(lines), lines[0]))
chs_n = cht_n = 0
for ln in lines[1:]:
    parts = ln.split(",")
    if len(parts) >= 6:
        if parts[1].strip():
            chs_n += 1
        if parts[2].strip():
            cht_n += 1
print("  rows=%d  chs_nonempty=%d  cht_nonempty=%d" % (len(lines) - 1, chs_n, cht_n))
for ln in lines[1:4]:
    print("  sample:", ln[:120])

mp = texts["txt_buildInAssetPathMap"]
for kw in ("cht", "chs", "ResourcesLang"):
    print("map|%s count=%d" % (kw, mp.count(kw)))
