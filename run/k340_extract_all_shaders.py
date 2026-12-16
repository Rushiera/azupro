# -*- coding: utf-8 -*-
"""全量提取 22 个含 Shader 包 → CatTemp/azupro-shader/shaders/。

产物：
  shaders/<safe>.json  meta（名字 / 属性 / keyword / subshader+pass / DXBC index）
  shaders/<safe>.bin   全部 DXBC 顺序拼接（json 里的 off/len 切片）
  shaders_index.json   一行一条：name / pkg / dxbc 数 / bytes / props / kw / pass

用法：py-run k340_extract_all_shaders.py
"""
import json
import os
import struct
import sys

import UnityPy
import UnityPy.helpers.ArchiveStorageManager as ASM
import lz4.block

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ASM.UNITY3D_SIGNATURE = b"#$manjuuunity*!@"
UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"
UnityPy.set_assetbundle_decrypt_key(b"z4l23bh5#35h&321")

RUN = os.path.dirname(os.path.abspath(__file__))
RES = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res"
OUT = r"D:\Mau\WorkSpace\tools\CatTemp\azupro-shader\shaders"
os.makedirs(OUT, exist_ok=True)


def cut_dxbc(buf):
    out = []
    pos = 0
    while True:
        pos = buf.find(b"DXBC", pos)
        if pos < 0:
            break
        if pos + 32 > len(buf):
            break
        total = struct.unpack_from("<I", buf, pos + 24)[0]
        nchunk = struct.unpack_from("<I", buf, pos + 28)[0]
        if total <= 32 or pos + total > len(buf) or nchunk <= 0:
            pos += 4
            continue
        out.append(buf[pos:pos + total])
        pos += total
    return out


def safe_name(nm):
    s = nm.replace("/", "__").replace("\\", "_")
    for ch in ':*?"<>|':
        s = s.replace(ch, "_")
    s = s.replace(" ", "_")
    return s[:120]


rows = []
with open(os.path.join(RUN, "bundle_names.jsonl"), "r", encoding="utf-8") as f:
    for line in f:
        line = line.strip()
        if not line:
            continue
        r = json.loads(line)
        t = r.get("types") or {}
        if t.get("Shader"):
            rows.append(r)

rows.sort(key=lambda r: -r.get("size", 0))
# 找路径（一次 walk）
names = {r["file"] for r in rows}
paths = {}
for root, dirs, files in os.walk(RES):
    for fn in files:
        if fn in names:
            paths[fn] = os.path.join(root, fn)

used = set()
index = []
total_dxbc = 0
total_bytes = 0
total_shaders = 0
for r in rows:
    fn = r["file"]
    p = paths.get(fn)
    if not p:
        print("MISSING", fn)
        continue
    env = UnityPy.load(p)
    for o in env.objects:
        if o.type.name != "Shader":
            continue
        tt = o.read_typetree()
        pf = tt.get("m_ParsedForm") or {}
        nm = pf.get("m_Name") or ""
        base = safe_name(nm)
        name_out = base
        k = 2
        while name_out in used:
            name_out = "%s__%d" % (base, k)
            k += 1
        used.add(name_out)

        subs = pf.get("m_SubShaders") or []
        passes = []
        for s in subs:
            for ps in (s.get("m_Passes") or []):
                st = ps.get("m_State") or {}
                passes.append(st.get("m_Name") or "")
        props = (pf.get("m_PropInfo") or {}).get("m_Props") or []
        prop_list = [{"n": x.get("m_Name"), "t": x.get("m_Type"), "d": x.get("m_Description"),
                      "a": x.get("m_Attributes"), "v": [x.get("m_DefValue[0]"), x.get("m_DefValue[1]"), x.get("m_DefValue[2]"), x.get("m_DefValue[3]")]}
                     for x in props]
        kw = pf.get("m_KeywordNames") or []
        blob = bytes(tt.get("compressedBlob") or b"")
        comp = tt.get("compressedLengths") or []
        decomp = tt.get("decompressedLengths") or []
        offs = tt.get("offsets") or []

        buf = bytearray()
        dlist = []
        for pi, pcl in enumerate(comp):
            for si in range(len(pcl)):
                off, clen, dlen = offs[pi][si], pcl[si], decomp[pi][si]
                if clen <= 0:
                    continue
                try:
                    dec = lz4.block.decompress(blob[off:off + clen], uncompressed_size=dlen)
                except Exception:
                    continue
                for data in cut_dxbc(dec):
                    o0 = len(buf)
                    buf += data
                    dlist.append({"off": o0, "len": len(data), "seg": si, "plat": pi})
        with open(os.path.join(OUT, name_out + ".bin"), "wb") as f:
            f.write(bytes(buf))
        meta = {
            "name": nm, "pkg": fn, "ab": r.get("ab") or "",
            "custom_editor": pf.get("m_CustomEditorName") or "",
            "fallback": pf.get("m_FallbackName") or "",
            "platforms": tt.get("platforms"),
            "stageCounts": tt.get("stageCounts"),
            "n_sub": len(subs), "passes": passes,
            "props": prop_list, "kw": list(kw),
            "dxbc_count": len(dlist), "dxbc_bytes": len(buf), "dxbc": dlist,
        }
        with open(os.path.join(OUT, name_out + ".json"), "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False)

        rec = {"name": nm, "file": name_out, "pkg": fn,
               "dxbc": len(dlist), "bytes": len(buf), "props": len(prop_list),
               "kw": len(kw), "passes": len(passes)}
        index.append(rec)
        total_dxbc += len(dlist)
        total_bytes += len(buf)
        total_shaders += 1
    print("done", fn, "cum shaders", total_shaders, flush=True)

with open(os.path.join(OUT, "..", "shaders_index.json"), "w", encoding="utf-8") as f:
    json.dump({"n_shaders": total_shaders, "dxbc": total_dxbc, "bytes": total_bytes,
               "rows": index}, f, ensure_ascii=False)

print("TOTAL shaders=%d dxbc=%d bytes=%.1f MB" % (total_shaders, total_dxbc, total_bytes / 1048576))
