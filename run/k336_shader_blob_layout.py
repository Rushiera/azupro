# -*- coding: utf-8 -*-
"""Shader blob 容器结构探针：DXBC 之外的 byte 里有什么（关键字表？常量名表？）。"""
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

blob = bytes(tt["compressedBlob"])
comp = tt["compressedLengths"][0]
decomp = tt["decompressedLengths"][0]
offs = tt["offsets"][0]

for i in (0, 1):
    out = lz4.block.decompress(blob[offs[i]:offs[i] + comp[i]], uncompressed_size=decomp[i])
    print("=" * 30, "blob", i, "len", len(out), "head", out[:64].hex())

    # DXBC 范围
    ranges = []
    pos = 0
    while True:
        pos = out.find(b"DXBC", pos)
        if pos < 0:
            break
        total = struct.unpack_from("<I", out, pos + 24)[0]
        nch = struct.unpack_from("<I", out, pos + 28)[0]
        if total > 32 and pos + total <= len(out) and nch > 0:
            ranges.append((pos, pos + total))
            pos += total
        else:
            pos += 4
    print("dxbc ranges:", len(ranges), "first:", ranges[:3], "last:", ranges[-1] if ranges else None)
    covered = sum(b - a for a, b in ranges)
    print("covered %d / %d" % (covered, len(out)))

    # 非 DXBC 区间（gap）大小
    gaps = []
    prev = 0
    for a, b in ranges:
        if a > prev:
            gaps.append((prev, a))
        prev = b
    if prev < len(out):
        gaps.append((prev, len(out)))
    print("gaps:", len(gaps), "top:", sorted([(b - a) for a, b in gaps], reverse=True)[:8])

    # 找 unity_LightData
    for needle in (b"unity_LightData", b"_MainTex", b"spirit", b"Visibility"):
        p = out.find(needle)
        while p >= 0:
            inr = next((k for k, (a, b) in enumerate(ranges) if a <= p < b), None)
            print("  %r @%d inside=%s ctx=%r" % (needle, p, inr, out[max(0, p - 30):p + 40]))
            p = out.find(needle, p + 1)
            if p >= 0 and needle != b"unity_LightData":
                break
    # blob 0 头 128 字节解释
    if i == 0:
        print("  head words:", [hex(x) for x in struct.unpack_from("<16I", out, 0)])
        print("  ascii head:", out[:200])
