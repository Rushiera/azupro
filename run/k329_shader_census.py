# -*- coding: utf-8 -*-
"""Shader 全量名册（第二轮）：解 22 个含 Shader 的 bundle → 名字 / 关键字 / 属性 / subshader。

用法：py-run k329_shader_census.py
产物：run/shader_census.json（逐 shader 一条）+ 控制台摘要
判据：去重 shader 名数；按前缀（Lens Render Pipeline/<族>）分布。
"""
import json
import os
import sys
import collections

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
NAMES = os.path.join(RUN, "bundle_names.jsonl")
RES = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res"
OUT = os.path.join(RUN, "shader_census.json")

# 1. 找 22 个含 Shader 的包（含 ShaderVariantCollection 的一并收）
bundle_files = []
with open(NAMES, "r", encoding="utf-8") as f:
    for line in f:
        line = line.strip()
        if not line:
            continue
        r = json.loads(line)
        t = r.get("types") or {}
        if t.get("Shader") or t.get("ShaderVariantCollection"):
            bundle_files.append((r["file"], r.get("size", 0), r.get("ab") or "", t.get("Shader", 0), t.get("ShaderVariantCollection", 0)))

print("含 Shader/SVC 的包 =", len(bundle_files), file=sys.stderr)

# 2. 找路径
paths = {}
for root, dirs, files in os.walk(RES):
    for fn in files:
        if fn in {b[0] for b in bundle_files}:
            paths[fn] = os.path.join(root, fn)

missing = [b[0] for b in bundle_files if b[0] not in paths]
print("路径找到 %d / %d · 缺 %s" % (len(paths), len(bundle_files), missing[:5]), file=sys.stderr)

shaders = []
svcs = []
for fn, size, ab, nsh, nsvc in sorted(bundle_files, key=lambda x: -x[1]):
    p = paths.get(fn)
    if not p:
        continue
    try:
        env = UnityPy.load(p)
    except Exception as e:
        print("LOAD FAIL", fn, type(e).__name__, str(e)[:200], file=sys.stderr)
        continue
    for o in env.objects:
        tn = o.type.name
        if tn == "Shader":
            try:
                tt = o.read_typetree()
                pf = tt.get("m_ParsedForm") or {}
                name = pf.get("m_Name") or ""
                subs = pf.get("m_SubShaders") or []
                npass = sum(len(s.get("m_Passes") or []) for s in subs)
                props = (pf.get("m_PropInfo") or {}).get("m_Props") or []
                kw = pf.get("m_KeywordNames") or []
                rec = {
                    "name": name,
                    "pkg": fn,
                    "pkg_size": size,
                    "ab": ab,
                    "custom_editor": pf.get("m_CustomEditorName") or "",
                    "fallback": pf.get("m_FallbackName") or "",
                    "n_sub": len(subs),
                    "n_pass": npass,
                    "n_props": len(props),
                    "n_kw": len(kw),
                    "kw": list(kw)[:60],
                    "props": [{"n": p2.get("m_Name"), "t": p2.get("m_Type"), "d": p2.get("m_Description"), "a": (p2.get("m_Attributes") or [])[:3]} for p2 in props],
                    "platforms": tt.get("platforms") or tt.get("m_Platforms") or [],
                    "stageCounts": tt.get("stageCounts") or [],
                    "baked": tt.get("m_ShaderIsBaked"),
                }
                shaders.append(rec)
            except Exception as e:
                print("SHADER READ FAIL", fn, o.path_id, type(e).__name__, str(e)[:200], file=sys.stderr)
        elif tn == "ShaderVariantCollection":
            try:
                tt = o.read_typetree()
                svcs.append({"pkg": fn, "name": tt.get("m_Name"), "n_sh": len(tt.get("m_Shaders") or []), "raw_keys": list(tt.keys())[:20]})
            except Exception as e:
                print("SVC READ FAIL", fn, type(e).__name__, str(e)[:200], file=sys.stderr)

with open(OUT, "w", encoding="utf-8") as f:
    json.dump({"shaders": shaders, "svcs": svcs}, f, ensure_ascii=False)

print("shader 对象 %d · SVC %d" % (len(shaders), len(svcs)))
names = collections.Counter(s["name"] for s in shaders)
print("去重 shader 名 =", len(names))
dups = [(k, v) for k, v in names.items() if v > 1]
print("重名（>1）= %d 个：" % len(dups), dups[:20])

fam = collections.Counter()
for n in names:
    parts = n.split("/")
    fam["/".join(parts[:2]) if len(parts) > 1 else n] += 1
print("\n== 前缀族（去重名） ==")
for k, v in fam.most_common(40):
    print("  %4d  %s" % (v, k))

print("\n== 按 n_props 排序 Top 25 ==")
for s in sorted(shaders, key=lambda x: -x["n_props"])[:25]:
    print("  props=%-3d kw=%-2d sub=%-2d pass=%-2d  %-70s  %s" % (s["n_props"], s["n_kw"], s["n_sub"], s["n_pass"], s["name"], s["pkg"]))
