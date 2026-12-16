# -*- coding: utf-8 -*-
"""抽样解 default_package 里最小的 N 个 bundle：列对象类型 + AssetBundle 逻辑名。

目的：确认「bundle 可解」的普适性 + 找 TD/表类 bundle（MonoBehaviour 密集、名字含 table）。
用法：py-run scan_bundles_shallow.py [N]
判据：每包能列出 types；AssetBundle.m_Name 是 `d_assets_...` 形态的逻辑路径。
"""
import glob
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

D = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res\default_package"
OUT = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\bundle_sample_scan.json"
N = int(sys.argv[1]) if len(sys.argv) > 1 else 60

files = [(os.path.getsize(p), p) for p in glob.glob(os.path.join(D, "*.r"))]
files.sort()
print("total=%d sampling smallest %d" % (len(files), N), flush=True)
out = []
for sz, p in files[:N]:
    rec = {"file": os.path.basename(p), "size": sz}
    try:
        env = UnityPy.load(p)
        types = {}
        ab = ""
        for o in env.objects:
            types[o.type.name] = types.get(o.type.name, 0) + 1
            if o.type.name == "AssetBundle" and not ab:
                try:
                    ab = o.read().m_Name
                except Exception:
                    pass
        rec["types"] = types
        rec["ab"] = ab
    except Exception as e:
        rec["err"] = str(e)[:120]
    out.append(rec)
    print("%9d %-46s %s" % (sz, rec.get("types"), ab[:70] if rec.get("ab") else rec.get("err", "")), flush=True)

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=1)
print("written", OUT)
