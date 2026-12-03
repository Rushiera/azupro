# -*- coding: utf-8 -*-
"""只读：打印 appConfig.runtimeSettingPolicy 与 SDKConfigSettings.Plist 全文。"""
import io
import json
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

app = json.loads(texts["appConfig"])
print("== runtimeSettingPolicy ==")
print(json.dumps(app.get("runtimeSettingPolicy"), ensure_ascii=False, indent=1))

sdk = json.loads(texts["SDKConfigSettings"])
print("\n== SDKConfigSettings.Plist ==")
print(json.dumps(sdk.get("Plist"), ensure_ascii=False, indent=1)[:2000])

print("\n== SDKConfigSettings.Version ==", sdk.get("Version"))
