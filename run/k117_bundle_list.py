# -*- coding: utf-8 -*-
"""列一个 .r 包的全部对象：类型计数 + TextAsset（名/长度）+ MonoBehaviour 名 + AssetBundle 名。

用法：py-run k117_bundle_list.py <file.r 或包内文件名> [包名]
"""
import os
import sys
from collections import Counter

import UnityPy
import UnityPy.helpers.ArchiveStorageManager as ASM

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ASM.UNITY3D_SIGNATURE = b"#$manjuuunity*!@"
UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"
UnityPy.set_assetbundle_decrypt_key(b"z4l23bh5#35h&321")

BASE = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res"
p = sys.argv[1]
if not os.path.isabs(p):
    pkg = sys.argv[2] if len(sys.argv) > 2 else "default_package"
    p = os.path.join(BASE, pkg, p)

print("file=%s size=%d" % (p, os.path.getsize(p)), flush=True)
env = UnityPy.load(p)
c = Counter(o.type.name for o in env.objects)
print("objects=%d types=%s" % (len(env.objects), dict(c.most_common(20))), flush=True)

texts, mbs, ab = [], [], ""
for o in env.objects:
    t = o.type.name
    if t == "AssetBundle":
        try:
            ab = o.read().m_Name
        except Exception:
            pass
    elif t == "TextAsset":
        try:
            d = o.read()
            texts.append((d.m_Name, len(d.m_Script), o.path_id))
        except Exception as e:
            texts.append(("?", -1, o.path_id))
    elif t == "MonoBehaviour":
        try:
            mbs.append((o.read().m_Name, o.path_id))
        except Exception:
            mbs.append(("?", o.path_id))

print("AssetBundle=%r" % ab, flush=True)
print("\nTextAsset n=%d" % len(texts), flush=True)
for n, ln, pid in texts[:200]:
    print("   %-60s len=%d pid=%s" % (n, ln, pid), flush=True)
print("\nMonoBehaviour n=%d" % len(mbs), flush=True)
for n, pid in mbs[:80]:
    print("   %-60s pid=%s" % (n, pid), flush=True)
