# -*- coding: utf-8 -*-
"""ShaderVariantCollection 全量名册：330 个 collection → 对应 shader + 预热变体关键字。"""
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
BUNDLE = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res\default_package\2e8tn8aorghhzuubqhhja.r"
OUT = os.path.join(RUN, "svc_census.json")

env = UnityPy.load(BUNDLE)
pid2name = {}
shaders = {}
for o in env.objects:
    if o.type.name == "Shader":
        tt = o.read_typetree()
        nm = (tt.get("m_ParsedForm") or {}).get("m_Name") or ""
        pid2name[o.path_id] = nm
        shaders[nm] = o.path_id

rows = []
unresolved = 0
for o in env.objects:
    if o.type.name != "ShaderVariantCollection":
        continue
    tt = o.read_typetree()
    name = tt.get("m_Name") or ""
    for entry in (tt.get("m_Shaders") or []):
        pptr = entry[0]
        vd = entry[1]
        variants = vd.get("variants") if isinstance(vd, dict) else vd
        spid = pptr.get("m_PathID") if isinstance(pptr, dict) else None
        snm = pid2name.get(spid, "")
        if not snm:
            unresolved += 1
        vs = []
        for v in (variants or []):
            vs.append({"kw": v.get("keywords") or "", "pt": v.get("passType")})
        rows.append({"collection": name, "shader": snm, "shader_pid": spid, "n_variants": len(vs), "variants": vs})

with open(OUT, "w", encoding="utf-8") as f:
    json.dump({"rows": rows}, f, ensure_ascii=False)

print("SVC rows:", len(rows), "unresolved:", unresolved)
import collections
per_shader = collections.Counter(r["shader"] for r in rows)
print("涉及 shader 数:", len(per_shader))
print("\n== 预热变体最多的 shader top 20 ==")
for k, v in per_shader.most_common(20):
    nv = sum(r["n_variants"] for r in rows if r["shader"] == k)
    print("  %3d collections · %5d variants  %s" % (v, nv, k))

kwcount = collections.Counter()
for r in rows:
    for v in r["variants"]:
        if v["kw"]:
            for k in v["kw"].split():
                kwcount[k] += 1
print("\n== SVC 里的关键字 top 40 ==")
for k, v in kwcount.most_common(40):
    print("  %5d  %s" % (v, k))
