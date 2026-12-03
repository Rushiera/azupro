# -*- coding: utf-8 -*-
"""只读：列出 resources.assets 里带名字的 MonoBehaviour（找 YooAssetSettings / AzurSettings 等配置对象）。"""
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
hits = []
total_mb = 0
for obj in env.objects:
    if obj.type.name != "MonoBehaviour":
        continue
    total_mb += 1
    try:
        nm = obj.peek_name()
    except Exception:  # noqa: BLE001
        nm = None
    if nm:
        hits.append((obj.path_id, nm))
print("monobehaviours=%d named=%d" % (total_mb, len(hits)))
kw = ("yoo", "asset", "setting", "azur", "catalog", "manifest", "decrypt", "key", "lang", "i18n")
for pid, nm in hits:
    low = nm.lower()
    if any(k in low for k in kw):
        print("  %5d %r" % (pid, nm))
print("--- first 40 named ---")
for pid, nm in hits[:40]:
    print("  %5d %r" % (pid, nm))
