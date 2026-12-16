# -*- coding: utf-8 -*-
"""Shader subprogram blob 探针 v2：精确按名取，打印 subshader 结构 + 解压子程序。"""
import os
import struct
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

BUNDLE = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res\default_package\2e8tn8aorghhzuubqhhja.r"
NEEDLE = sys.argv[1] if len(sys.argv) > 1 else "Lens Render Pipeline/Character/Standard"

env = UnityPy.load(BUNDLE)
picked = None
for o in env.objects:
    if o.type.name != "Shader":
        continue
    tt = o.read_typetree()
    nm = (tt.get("m_ParsedForm") or {}).get("m_Name") or ""
    if nm == NEEDLE:
        picked = (o, tt)
        break

if not picked:
    print("not found exact:", NEEDLE)
    raise SystemExit(1)

o, tt = picked
pf = tt["m_ParsedForm"]
print("name:", pf["m_Name"])
print("shader tt keys:", list(tt.keys()))
print("platforms:", tt.get("platforms"))
print("stageCounts:", tt.get("stageCounts"))
print("compressedLengths:", tt.get("compressedLengths"))
print("decompressedLengths:", tt.get("decompressedLengths"))
print("offsets:", tt.get("offsets"))
blob = tt.get("compressedBlob")
print("blob type:", type(blob), "len:", len(blob) if blob is not None else None)

subs = pf.get("m_SubShaders") or []
print("n sub:", len(subs))
for i, s in enumerate(subs[:3]):
    print(" sub[%d] keys:" % i, list(s.keys()))
    print("   m_Tags:", s.get("m_Tags"))
    print("   m_LOD:", s.get("m_LOD"))
    passes = s.get("m_Passes") or []
    print("   n pass:", len(passes))
    for j, p in enumerate(passes[:6]):
        print("     pass[%d] keys:" % j, list(p.keys()))
        print("       name:", p.get("m_Name"), "state:", str(p.get("m_State"))[:500])
        print("       program:", str(p.get("m_Program"))[:300])
        print("       tags:", p.get("m_Tags"))

# 解压所有 subprogram
try:
    import lz4.block as lb
except Exception as e:
    print("lz4 missing:", e)
    lb = None

if blob and lb:
    blob = bytes(blob) if not isinstance(blob, (bytes, bytearray)) else blob
    comp = tt.get("compressedLengths") or []
    decomp = tt.get("decompressedLengths") or []
    offs = tt.get("offsets") or []
    print("\n== subprogram blobs ==")
    for pi in range(len(comp)):
        for si in range(len(comp[pi])):
            clen, dlen, off = comp[pi][si], decomp[pi][si], offs[pi][si]
            raw = blob[off:off + clen]
            print(" [%d][%d] off=%d clen=%d dlen=%d head=%s" % (pi, si, off, clen, dlen, bytes(raw[:16]).hex()))
            if clen == 0:
                continue
            try:
                out = lb.decompress(bytes(raw), uncompressed_size=dlen)
                print("   decompressed %d head=%r magic=%r DXBC=%s" % (
                    len(out), out[:16], out[:4], out[:4] == b"DXBC"))
                if out[:4] == b"DXBC":
                    total = struct.unpack("<I", out[24:28])[0]
                    nchunks = struct.unpack("<I", out[28:32])[0]
                    print("   total=%d nchunks=%d" % (total, nchunks))
                    for k in range(nchunks):
                        co = struct.unpack("<I", out[32 + k * 4:36 + k * 4])[0]
                        print("     chunk@%d: %r" % (co, out[co:co + 4]))
                    outp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shader_dxbc_probe_%d_%d.bin" % (pi, si))
                    with open(outp, "wb") as f:
                        f.write(out)
                    print("   dumped ->", outp)
            except Exception as e:
                print("   lz4 fail:", type(e).__name__, str(e)[:200])
