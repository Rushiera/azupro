# -*- coding: utf-8 -*-
"""Material → Shader 跨包解析：全量 1,526 个含 Material 的 bundle → materials.jsonl + shader_usage.json。

判据：每条 Material 的 m_Shader（跨包 PPtr → externals → CAB → shader bundle 的 pathID→名）
用法：py-run k342_material_scan.py
"""
import collections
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
OUTDIR = r"D:\Mau\WorkSpace\tools\CatTemp\azupro-shader"
os.makedirs(OUTDIR, exist_ok=True)

# cab → file
cab2file = {}
with open(os.path.join(RUN, "idx_default_cabs.jsonl"), "r", encoding="utf-8") as f:
    for line in f:
        line = line.strip()
        if not line:
            continue
        r = json.loads(line)
        for c in r.get("cabs") or []:
            cab2file[c] = r["file"]

# 22 个 shader 包 + 全量 material 包
shader_files = []
mat_files = []
with open(os.path.join(RUN, "bundle_names.jsonl"), "r", encoding="utf-8") as f:
    for line in f:
        line = line.strip()
        if not line:
            continue
        r = json.loads(line)
        t = r.get("types") or {}
        if t.get("Shader"):
            shader_files.append(r["file"])
        if t.get("Material"):
            mat_files.append(r["file"])

print("shader bundles", len(shader_files), "material bundles", len(mat_files), flush=True)

paths = {}
target = set(shader_files) | set(mat_files)
for root, dirs, files in os.walk(RES):
    for fn in files:
        if fn in target:
            paths[fn] = os.path.join(root, fn)

# cab → {path_id: shader name}
shader_maps = {}
for fn in shader_files:
    p = paths.get(fn)
    if not p:
        print("MISS shader bundle", fn)
        continue
    env = UnityPy.load(p)
    pid2name = {}
    for o in env.objects:
        if o.type.name == "Shader":
            tt = o.read_typetree()
            nm = (tt.get("m_ParsedForm") or {}).get("m_Name") or ""
            pid2name[o.path_id] = nm
    # 该 bundle 的 cab（取不含 .resS 的）
    cabs = [c for c in cab2file if cab2file[c] == fn]
    for c in cabs:
        if c.endswith(".resS"):
            continue
        shader_maps[c] = pid2name
    print("shader cab", fn, "->", [c for c in cabs if not c.endswith('.resS')][:2], "n=", len(pid2name), flush=True)

print("shader cab maps:", len(shader_maps), flush=True)

out = open(os.path.join(OUTDIR, "materials.jsonl"), "w", encoding="utf-8")
usage = collections.Counter()
unresolved = 0
nmat = 0
bad = 0

def conv_saved(sp):
    f = {}
    c = {}
    for it in (sp.get("m_Floats") or []):
        try:
            f[it[0]] = it[1] if not isinstance(it[1], (list, dict)) else str(it[1])[:60]
        except Exception:
            pass
    for it in (sp.get("m_Colors") or []):
        try:
            v = it[1]
            c[it[0]] = v if isinstance(v, (int, float)) else [x for x in (v.values() if isinstance(v, dict) else v)][:4]
        except Exception:
            pass
    return f, c

for i, fn in enumerate(mat_files):
    p = paths.get(fn)
    if not p:
        continue
    try:
        env = UnityPy.load(p)
    except Exception as e:
        bad += 1
        continue
    for o in env.objects:
        if o.type.name != "Material":
            continue
        try:
            tt = o.read_typetree()
        except Exception:
            continue
        nmat += 1
        nm = tt.get("m_Name") or ""
        sh = tt.get("m_Shader") or {}
        fid = sh.get("m_FileID", 0)
        pid = sh.get("m_PathID", 0)
        cab = ""
        try:
            if fid == 0:
                cab = getattr(o.assets_file, "name", "")
            else:
                exts = o.assets_file.externals
                epath = exts[fid - 1].path
                cab = epath.replace("\\", "/").split("/")[-1]
        except Exception:
            cab = ""
        sname = ""
        m = shader_maps.get(cab)
        if m:
            sname = m.get(pid, "")
        if not sname:
            unresolved += 1
        kw = tt.get("m_ValidKeywords") or tt.get("m_ShaderKeywords") or []
        if isinstance(kw, str):
            kw = kw.split()
        sp = tt.get("m_SavedProperties") or {}
        f, c = conv_saved(sp)
        rec = {"b": fn, "m": nm, "s": sname, "kw": list(kw), "f": f, "c": c,
               "n": {"t": len(sp.get("m_TexEnvs") or []), "i": len(sp.get("m_Ints") or [])}}
        out.write(json.dumps(rec, ensure_ascii=False) + "\n")
        usage[sname] += 1
    if (i + 1) % 200 == 0:
        print("prog", i + 1, "/", len(mat_files), "mats", nmat, "unres", unresolved, flush=True)

out.close()
with open(os.path.join(OUTDIR, "shader_usage.json"), "w", encoding="utf-8") as f:
    json.dump({"total_materials": nmat, "unresolved": unresolved,
               "usage": usage.most_common()}, f, ensure_ascii=False)

print("DONE mats=%d unresolved=%d badbundle=%d shaders_used=%d" % (nmat, unresolved, bad, len(usage)))
print("top 20:", usage.most_common(20))
