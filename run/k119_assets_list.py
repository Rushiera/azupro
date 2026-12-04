# -*- coding: utf-8 -*-
"""列一个 Unity 资产文件（.assets / level0 / globalgamemanagers）的对象类型与 TextAsset。

用法：py-run k119_assets_list.py <文件路径> [只列 TextAsset 名前缀]
"""
import os
import sys
from collections import Counter

import UnityPy

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"
p = sys.argv[1]
print("file=%s size=%d" % (p, os.path.getsize(p)), flush=True)
env = UnityPy.load(p)
c = Counter(o.type.name for o in env.objects)
print("objects=%d" % len(env.objects), flush=True)
for k, v in c.most_common(30):
    print("   %-28s %d" % (k, v), flush=True)

texts = []
for o in env.objects:
    if o.type.name == "TextAsset":
        try:
            d = o.read()
            texts.append((d.m_Name, len(d.m_Script)))
        except Exception:
            texts.append(("?", -1))
print("\nTextAsset n=%d" % len(texts), flush=True)
for n, ln in texts[:300]:
    print("   %-60s len=%d" % (n, ln), flush=True)
