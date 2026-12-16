# -*- coding: utf-8 -*-
"""azupro Shader DXBC 提取：compressedBlob → lz4 → 按 DXBC 容器头切分 → 落盘。

用法：py-run k334_extract_dxbc.py [--filter 子串,子串] [--out DIR] [--all]
判据：每个 dxbc 的 totalSize == 切片长度；chunks>=1；index.json 汇总。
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

BUNDLE = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res\default_package\2e8tn8aorghhzuubqhhja.r"
OUT = r"D:\Mau\WorkSpace\tools\CatTemp\azupro-shader\dxbc"

args = sys.argv[1:]
filt = ""
if "--filter" in args:
    filt = args[args.index("--filter") + 1]
if "--out" in args:
    OUT = args[args.index("--out") + 1]
do_all = "--all" in args
filters = [x.strip() for x in filt.split(",") if x.strip()]

os.makedirs(OUT, exist_ok=True)


def cut_dxbc(buf):
    out = []
    pos = 0
    idx = 0
    while True:
        pos = buf.find(b"DXBC", pos)
        if pos < 0:
            break
        if pos + 32 > len(buf):
            break
        total = struct.unpack_from("<I", buf, pos + 24)[0]
        nchunk = struct.unpack_from("<I", buf, pos + 28)[0]
        if total <= 0 or pos + total > len(buf) or nchunk <= 0:
            pos += 4
            continue
        out.append((idx, buf[pos:pos + total], nchunk))
        idx += 1
        pos += total
    return out


env = UnityPy.load(BUNDLE)
index = []
n_sh = 0
for o in env.objects:
    if o.type.name != "Shader":
        continue
    tt = o.read_typetree()
    nm = (tt.get("m_ParsedForm") or {}).get("m_Name") or ""
    if not do_all and filters and not any(f.lower() in nm.lower() for f in filters):
        continue
    n_sh += 1
    blob = bytes(tt.get("compressedBlob") or b"")
    comp = tt.get("compressedLengths") or []
    decomp = tt.get("decompressedLengths") or []
    offs = tt.get("offsets") or []
    safe = nm.replace("/", "_").replace(" ", "_")
    n_dxbc = 0
    for pi, pcl in enumerate(comp):
        for si in range(len(pcl)):
            off, clen, dlen = offs[pi][si], pcl[si], decomp[pi][si]
            raw = blob[off:off + clen]
            try:
                dec = lz4.block.decompress(raw, uncompressed_size=dlen)
            except Exception as e:
                print("LZ4_FAIL", nm, pi, si, str(e)[:120])
                continue
            pieces = cut_dxbc(dec)
            for idx, data, nchunk in pieces:
                p = os.path.join(OUT, "%s__p%d_s%d_%d.dxbc" % (safe, pi, si, idx))
                with open(p, "wb") as f:
                    f.write(data)
                index.append({"shader": nm, "platform": pi, "seg": si, "part": idx,
                              "path": p, "bytes": len(data), "chunks": nchunk})
                n_dxbc += 1
    print("%-70s segs=%d dxbc=%d" % (nm, len(pcl) if comp else 0, n_dxbc))

with open(os.path.join(OUT, "index.json"), "w", encoding="utf-8") as f:
    json.dump({"shaders": n_sh, "dxbc": index}, f, ensure_ascii=False)
print("TOTAL shaders=%d dxbc=%d" % (n_sh, len(index)))
