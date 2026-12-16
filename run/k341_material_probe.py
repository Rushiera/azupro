# -*- coding: utf-8 -*-
"""Material → shader 跨包解析探针：看一眼 Material typetree 与 externals 形状。"""
import json
import os
import sys

import UnityPy
import UnityPy.helpers.ArchiveStorageManager as ASM

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ASM.UNITY3D_SIGNATURE = b"#$manjuuunity*!@"
UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"
UnityPy.set_assetbundle_decrypt_key(b"z4l23bh5#35h&321")

RUN = os.path.dirname(os.path.abspath(__file__))
RES = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res"

cand = None
with open(os.path.join(RUN, "bundle_names.jsonl"), "r", encoding="utf-8") as f:
    for line in f:
        line = line.strip()
        if not line:
            continue
        r = json.loads(line)
        t = r.get("types") or {}
        if t.get("Material") and t.get("Material") >= 1 and r["size"] < 2000000:
            cand = r
            break

print("cand:", cand["file"], cand["size"], cand["ab"][:80])
paths = {}
for root, dirs, files in os.walk(RES):
    for fn in files:
        if fn == cand["file"]:
            paths[fn] = os.path.join(root, fn)
p = paths[cand["file"]]
env = UnityPy.load(p)
print("objects:", len(env.objects))
for o in env.objects:
    if o.type.name != "Material":
        continue
    tt = o.read_typetree()
    print("Material keys:", list(tt.keys())[:30])
    print("m_Name:", tt.get("m_Name"))
    print("m_Shader:", tt.get("m_Shader"))
    kws = tt.get("m_ShaderKeywords") or tt.get("m_ValidKeywords")
    print("keywords:", repr(kws)[:300])
    sp = tt.get("m_SavedProperties")
    if isinstance(sp, dict):
        print("saved keys:", list(sp.keys()))
        print("  m_TexEnvs n:", len(sp.get("m_TexEnvs") or []))
    # externals
    try:
        af = o.assets_file
        print("assets_file name:", getattr(af, "name", "?"))
        exts = getattr(af, "externals", None)
        print("externals:", exts)
    except Exception as e:
        print("externals err", e)
    break

# 另外一个视角：看 env.files 结构
try:
    print("env files:", getattr(env, "files", None) and list(env.files.keys())[:5])
except Exception as e:
    print(e)
