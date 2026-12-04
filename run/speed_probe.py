# -*- coding: utf-8 -*-
"""测速：UnityPy 打开 .r 并只读 AssetBundle.m_Name 的单包成本（分大小档抽样）。

目的：为「全库 9,263 包扫 m_Name」估时；决定单进程 / 多进程 / 是否只解头部。
用法：py-run speed_probe.py [每档个数]
判据：输出每档 median 秒；总耗时 = Σ(档内个数 × 档 median)。
"""
import glob
import os
import statistics
import sys
import time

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
N = int(sys.argv[1]) if len(sys.argv) > 1 else 3

files = [(os.path.getsize(p), p) for p in glob.glob(os.path.join(D, "*.r"))]
files.sort()
total = len(files)
print("total=%d" % total, flush=True)

# 六档：min / 10% / 30% / 50% / 70% / 90% / 99%
marks = [0.0, 0.10, 0.30, 0.50, 0.70, 0.90, 0.99]
bounds = [files[0][0]] + [files[int(total * m) - 1][0] for m in marks[1:]]
print("size bounds:", bounds, flush=True)

for m in marks:
    idx = min(int(total * m), total - 1)
    sub = files[idx: idx + N]
    times = []
    names = []
    for sz, p in sub:
        t0 = time.time()
        try:
            env = UnityPy.load(p)
            ab = ""
            for o in env.objects:
                if o.type.name == "AssetBundle":
                    try:
                        ab = o.read().m_Name
                    except Exception:
                        pass
                    break
            names.append(ab)
        except Exception as e:
            names.append("ERR:" + str(e)[:60])
        times.append(time.time() - t0)
    med = statistics.median(times) if times else 0
    print("p%-4s size=%9d n=%d median=%.3fs max=%.3fs  %s"
          % (int(m * 100), sub[0][0] if sub else 0, len(sub), med, max(times) if times else 0,
             (names[0][:50] if names else "")), flush=True)
