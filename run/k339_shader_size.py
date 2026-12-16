# -*- coding: utf-8 -*-
"""shader 面大小汇总：22 个含 shader 包的磁盘体积 + 主包 compressedBlob 总量。"""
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

rows = []
with open(os.path.join(RUN, "bundle_names.jsonl"), "r", encoding="utf-8") as f:
    for line in f:
        line = line.strip()
        if not line:
            continue
        r = json.loads(line)
        t = r.get("types") or {}
        if t.get("Shader") or t.get("ShaderVariantCollection"):
            rows.append(r)

tot = sum(r["size"] for r in rows)
print("22 个含 shader/SVC 包：磁盘合计 %.1f MB" % (tot / 1048576))
for r in sorted(rows, key=lambda x: -x["size"])[:5]:
    print("   %10d bytes  %s" % (r["size"], r["file"]))

env = UnityPy.load(BUNDLE)
cblob = 0
n = 0
for o in env.objects:
    if o.type.name != "Shader":
        continue
    tt = o.read_typetree()
    n += 1
    cblob += len(bytes(tt.get("compressedBlob") or b""))
print("主包 %d shader · compressedBlob 合计 %.1f MB · 平均 %.0f KB/个" % (n, cblob / 1048576, cblob / max(n, 1) / 1024))
print("主包文件 85,236,647 B (81.3 MB) · uncompressed DXBC 1133.3 MB")
print("膨胀比 = %.1fx" % (1133.3 / (cblob / 1048576) if cblob else 0))
