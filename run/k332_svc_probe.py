# -*- coding: utf-8 -*-
"""ShaderVariantCollection 探针：看结构 + 统计「被预热的 (shader, 关键字组合)」。"""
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
CEN = os.path.join(RUN, "shader_census.json")
RES = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res"

with open(CEN, "r", encoding="utf-8") as f:
    doc = json.load(f)

svcs = doc.get("svcs") or []
print("census svcs:", len(svcs), "sample:", svcs[:3])

pkgs = sorted({s["pkg"] for s in svcs})
print("svc 包:", pkgs[:10], len(pkgs))

# 找路径
paths = {}
for root, dirs, files in os.walk(RES):
    for fn in files:
        if fn in pkgs:
            paths[fn] = os.path.join(root, fn)

shown = 0
for fn in pkgs[:3]:
    p = paths.get(fn)
    if not p:
        print("missing", fn)
        continue
    env = UnityPy.load(p)
    for o in env.objects:
        if o.type.name != "ShaderVariantCollection":
            continue
        tt = o.read_typetree()
        if shown == 0:
            print("== typetree keys:", list(tt.keys()))
            print("   m_Name:", tt.get("m_Name"))
            print("   m_Shaders n:", len(tt.get("m_Shaders") or []))
            s0 = (tt.get("m_Shaders") or [None])[0]
            print("   m_Shaders[0]:", json.dumps(s0, ensure_ascii=False)[:1500] if s0 else None)
            shown += 1
