# -*- coding: utf-8 -*-
"""Shader 编译面普查：全部 388 shader 的 DXBC 总数 / 字节 / 阶段（vs/ps/…）分布。

用法：py-run k337_shader_dxbc_stats.py
产物：run/shader_stats.json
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
BUNDLE = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res\default_package\2e8tn8aorghhzuubqhhja.r"
OUT = os.path.join(RUN, "shader_stats.json")

# DXBC SHDR 程序类型 token（低 16 位 = 版本，高位 = 类型）
PTYPE = {0xFFFE: "ps", 0xFFFD: "vs", 0x4753: "gs", 0x4853: "hs", 0x4453: "ds", 0x4353: "cs"}


def shdr_type(dxbc):
    """找 SHDR chunk，读 program type。返回 'vs'/'ps'/... 或 '?'。"""
    try:
        nch = struct.unpack_from("<I", dxbc, 28)[0]
        for i in range(nch):
            off = struct.unpack_from("<I", dxbc, 32 + i * 4)[0]
            if dxbc[off:off + 4] == b"SHDR":
                # SHDR: u32 size; 之后是 program header：先 2 个 u32？试偏移 8 与 4 的常见布局
                # DXBC (SM4/5) SHDR data: [0]=unknown, [4]=programType(0xFFFE 等) ...
                for probe in (4, 8):
                    v = struct.unpack_from("<I", dxbc, off + 8 + probe)[0]
                    if (v & 0xFFFF) in PTYPE:
                        return PTYPE[v & 0xFFFF]
                v = struct.unpack_from("<I", dxbc, off + 8 + 4)[0]
                return "?%08x" % v
    except Exception:
        pass
    return "?"


env = UnityPy.load(BUNDLE)
rows = []
tot_dxbc = 0
tot_bytes = 0
for o in env.objects:
    if o.type.name != "Shader":
        continue
    tt = o.read_typetree()
    nm = (tt.get("m_ParsedForm") or {}).get("m_Name") or ""
    blob = bytes(tt.get("compressedBlob") or b"")
    comp = tt.get("compressedLengths") or []
    decomp = tt.get("decompressedLengths") or []
    offs = tt.get("offsets") or []
    n_dxbc = 0
    n_bytes = 0
    stages = {}
    n_seg = 0
    for pi, pcl in enumerate(comp):
        for si in range(len(pcl)):
            n_seg += 1
            off, clen, dlen = offs[pi][si], pcl[si], decomp[pi][si]
            if clen <= 0:
                continue
            try:
                dec = lz4.block.decompress(blob[off:off + clen], uncompressed_size=dlen)
            except Exception:
                continue
            pos = 0
            while True:
                pos = dec.find(b"DXBC", pos)
                if pos < 0:
                    break
                if pos + 32 > len(dec):
                    break
                total = struct.unpack_from("<I", dec, pos + 24)[0]
                nchunk = struct.unpack_from("<I", dec, pos + 28)[0]
                if total <= 32 or pos + total > len(dec) or nchunk <= 0:
                    pos += 4
                    continue
                st = shdr_type(dec[pos:pos + total])
                stages[st] = stages.get(st, 0) + 1
                n_dxbc += 1
                n_bytes += total
                pos += total
    rows.append({"name": nm, "segs": n_seg, "dxbc": n_dxbc, "bytes": n_bytes, "stages": stages})
    tot_dxbc += n_dxbc
    tot_bytes += n_bytes

with open(OUT, "w", encoding="utf-8") as f:
    json.dump({"shaders": rows, "total_dxbc": tot_dxbc, "total_bytes": tot_bytes}, f, ensure_ascii=False)

print("shaders=%d  total_dxbc=%d  total_bytes=%.1f MB" % (len(rows), tot_dxbc, tot_bytes / 1048576))
print("\n== top 20 by dxbc count ==")
for r in sorted(rows, key=lambda x: -x["dxbc"])[:20]:
    print("  dxbc=%-4d bytes=%-9d segs=%-3d %-58s %s" % (r["dxbc"], r["bytes"], r["segs"], r["name"], r["stages"]))

stg = {}
for r in rows:
    for k, v in r["stages"].items():
        stg[k] = stg.get(k, 0) + v
print("\n== 阶段分布 ==", dict(sorted(stg.items(), key=lambda x: -x[1])))
zero = [r["name"] for r in rows if r["dxbc"] == 0]
print("dxbc=0 的 shader：%d 个" % len(zero), zero[:20])
print("total rows:", len(rows))
