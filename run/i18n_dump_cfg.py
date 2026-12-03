# -*- coding: utf-8 -*-
"""只读：打印 appConfig 标量字段 + SDKConfigSettings 结构（找语言来源）。"""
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
print("== appConfig scalars ==")
for k, v in app.items():
    if isinstance(v, (dict, list)):
        print("  %s : <%s len=%d>" % (k, type(v).__name__, len(v)))
    else:
        print("  %s = %r" % (k, v))

sdk = json.loads(texts["SDKConfigSettings"])
print("\n== SDKConfigSettings top keys ==")
print("  ", list(sdk.keys()))
regs = sdk.get("Regions", {})
print("  Regions keys:", list(regs.keys()))
for name, r in regs.items():
    if isinstance(r, dict):
        print("  [%s] keys=%s" % (name, list(r.keys())))
        for k2 in ("Lang", "Language", "Sdk_Pid", "Sdk_Url", "Brand"):
            if k2 in r:
                print("      %s = %r" % (k2, r[k2]))

print("\n== txt_buildInAssetPathMap head ==")
head = texts.get("txt_buildInAssetPathMap", "")[:600]
print(head)
