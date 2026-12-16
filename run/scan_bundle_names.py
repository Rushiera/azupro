# -*- coding: utf-8 -*-
"""全量扫 default_package 的 .r：只读 AssetBundle.m_Name + 对象类型计数（不解 typetree）。

为什么：bundle 名是「扁平化逻辑路径」（`d_assets_resourcesassets_config_*`），
        表 / 配置数据按目录命名，所以名字足以把 TD 表候选缩到少数几个包。
成本：实测单包 median 5–18 ms（p99 档 86 ms）→ 全库 9,263 包约 2–4 min。

用法（后台）：proc-start python.exe [scan_bundle_names.py]
产物：run/bundle_names.jsonl（每行 {file,size,ab,types}）+ run/bundle_names.log
断点续跑：已在 jsonl 里的 file 跳过；中途失败重跑即续。
判据：行数 == 9,263 且 err 行占比 < 2%。
"""
import glob
import json
import os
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
# 关掉每包一次的 UnityVersionFallbackWarning（否则 stderr 会淹）
import warnings
warnings.filterwarnings("ignore")

D = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res\default_package"
OUT = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\bundle_names.jsonl"

LOG = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\bundle_names.log"
_lf = open(LOG, "a", encoding="utf-8")


def log(msg, **kw):
    """同时写 stdout 与日志文件（后台进程 stdout 可能丢）；**kw 吞掉误传的 flush。"""
    print(msg, flush=True)
    _lf.write(msg + "\n")
    _lf.flush()


done = set()
if os.path.exists(OUT):
    with open(OUT, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                done.add(json.loads(line)["file"])
            except Exception:
                pass

files = [(os.path.getsize(p), p) for p in glob.glob(os.path.join(D, "*.r"))]
files.sort()
total = len(files)
todo = [(s, p) for s, p in files if os.path.basename(p) not in done]
if len(sys.argv) > 1:
    todo = todo[: int(sys.argv[1])]
log("total=%d done=%d todo=%d" % (total, len(done), len(todo)), flush=True)

t0 = time.time()
errs = 0
with open(OUT, "a", encoding="utf-8") as out:
    for i, (sz, p) in enumerate(todo):
        rec = {"file": os.path.basename(p), "size": sz}
        try:
            env = UnityPy.load(p)
            types = {}
            ab = ""
            for o in env.objects:
                n = o.type.name
                types[n] = types.get(n, 0) + 1
                if n == "AssetBundle" and not ab:
                    try:
                        ab = o.read().m_Name
                    except Exception:
                        pass
            rec["types"] = types
            rec["ab"] = ab
        except Exception as e:
            errs += 1
            rec["err"] = "%s: %s" % (type(e).__name__, str(e)[:120])
        out.write(json.dumps(rec, ensure_ascii=False) + "\n")
        if (i + 1) % 200 == 0 or (i + 1) == len(todo):
            out.flush()
            el = time.time() - t0
            rate = (i + 1) / el if el else 0
            eta = (len(todo) - i - 1) / rate if rate else 0
            log("%5d/%5d  %.1fs  %.1f pkg/s  eta %.0fs  err=%d"
                  % (i + 1, len(todo), el, rate, eta, errs), flush=True)

log("DONE errs=%d elapsed=%.1fs" % (errs, time.time() - t0), flush=True)
