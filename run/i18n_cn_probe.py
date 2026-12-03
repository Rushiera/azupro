# -*- coding: utf-8 -*-
"""只读：国服 resources.assets 对照——appConfig 语言字段 / TextAsset 清单 / 路径树语言目录。"""
import io
import json
import pathlib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import UnityPy

P = pathlib.Path(r"D:\SteamLibrary\Game\YostarGames\AzurPromilia\AzurPromilia_Game\AzurPromilia_Data\resources.assets")
print("size=%d" % P.stat().st_size)
env = UnityPy.load(io.BytesIO(P.read_bytes()))
texts = {}
names = []
for obj in env.objects:
    if obj.type.name != "TextAsset":
        continue
    d = obj.read()
    names.append((obj.path_id, d.m_Name, len(d.m_Script)))
    texts[d.m_Name] = d.m_Script
print("textassets=%d" % len(names))
for pid, nm, ln in names:
    print("  %4d %-32r chars=%d" % (pid, nm, ln))

if "appConfig" in texts:
    app = json.loads(texts["appConfig"])
    print("\n== CN appConfig ==")
    for k in ("channel", "region", "language", "supportedLanguage", "appVersion", "jobName", "zoneId", "isInner"):
        print("  %s = %r" % (k, app.get(k)))

if "txt_buildInAssetPathMap" in texts:
    mp = texts["txt_buildInAssetPathMap"]
    lines = mp.splitlines()
    print("\n== CN pathMap lines=%d ==" % len(lines))
    for kw in ("cht", "chs", "ResourcesLang", "zh-Hans", "zh-Hant"):
        print("  %-14s count=%d" % (kw, mp.count(kw)))
    try:
        i = lines.index("ResourcesLang")
        print("  ResourcesLang subtree:", ",".join(lines[i:i + 70]))
    except ValueError:
        print("  ResourcesLang not in lines")

if "builtInLangString" in texts:
    csv = texts["builtInLangString"]
    l0 = csv.splitlines()[0]
    print("\n== CN builtInLangString header=%r lines=%d ==" % (l0, len(csv.splitlines())))
