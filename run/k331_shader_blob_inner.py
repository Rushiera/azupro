# -*- coding: utf-8 -*-
"""Shader subprogram blob 内层格式探针：解压后找 DXBC / 字符串 / 结构线索。"""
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
NEEDLE = "Lens Render Pipeline/Character/Standard"

env = UnityPy.load(BUNDLE)
tt = None
for o in env.objects:
    if o.type.name != "Shader":
        continue
    t = o.read_typetree()
    if (t.get("m_ParsedForm") or {}).get("m_Name") == NEEDLE:
        tt = t
        break

import lz4.block as lb
blob = bytes(tt["compressedBlob"])
comp = tt["compressedLengths"][0]
decomp = tt["decompressedLengths"][0]
offs = tt["offsets"][0]
print("nblob:", len(comp), "stageCounts:", tt.get("stageCounts"), "platforms:", tt.get("platforms"))

for i in range(min(3, len(comp))):
    raw = blob[offs[i]:offs[i] + comp[i]]
    out = lb.decompress(raw, uncompressed_size=decomp[i])
    print("==", i, "len", len(out), "head", out[:32].hex())
    for magic in (b"DXBC", b"DXIL", b"vs_5_0", b"ps_5_0", b"ISGN", b"OSGN", b"SHDR", b"RDEF", b"SPIR-V", b"glsl", b"unity"):
        n = out.count(magic)
        if n:
            pos = out.find(magic)
            print("   %-8s x%d first@%d ctx=%r" % (magic, n, pos, out[max(0, pos - 16):pos + 32]))
    # 尾部
    print("   tail:", out[-32:].hex())
