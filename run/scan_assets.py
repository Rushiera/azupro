# -*- coding: utf-8 -*-
"""用 UnityPy 扫 bundle 内 asset 名/类型，定位「文本表 / 本地化 / 字体」候选。

范围（成本可控）：
  A) default_package 下 < 1.2 MB 的 bundle（文本表候选，~54 个）
  B) raw_nostreaming_package 全部（3952 个 <100K，像是原始小资源）
  C) raw_base_package 全部（16 个）
输出：workspace:azupro/raw/azupro/run/asset_scan_jp.json + 控制台 top 摘要

判据：asset 名/类型命中 local|lang|text|string|dialog|msg|font → 候选清单
"""
import os, json, collections, traceback

import UnityPy
UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.0f1"

JP = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res"
KEY = ("local", "lang", "text", "string", "dialog", "msg", "word", "font", "i2", "tip", "name")

def targets():
    out = []
    d = os.path.join(JP, "default_package")
    for n in os.listdir(d):
        if not n.endswith(".r"):
            continue
        p = os.path.join(d, n)
        if os.path.getsize(p) < 1.2 * 1024 * 1024:
            out.append(p)
    for pkg in ("raw_nostreaming_package", "raw_base_package", "static_package"):
        d = os.path.join(JP, pkg)
        if not os.path.isdir(d):
            continue
        for n in os.listdir(d):
            if n.endswith(".r"):
                out.append(os.path.join(d, n))
    return out

def main():
    files = targets()
    type_hist = collections.Counter()
    hits = []
    errs = collections.Counter()
    for i, p in enumerate(files):
        try:
            env = UnityPy.load(p)
        except Exception as e:
            errs[type(e).__name__] += 1
            continue
        try:
            for obj in env.objects:
                t = obj.type.name if hasattr(obj.type, "name") else str(obj.type)
                type_hist[t] += 1
                try:
                    nm = obj.peek_name() or ""
                except Exception:
                    nm = ""
                low = (nm or "").lower()
                if any(k in low for k in KEY) or t in ("TextAsset", "MonoBehaviour", "Font"):
                    hits.append({"bundle": os.path.basename(p),
                                 "pkg": os.path.basename(os.path.dirname(p)),
                                 "size": os.path.getsize(p),
                                 "type": t, "name": nm,
                                 "pathid": getattr(obj, "path_id", None)})
        except Exception:
            errs["iter"] += 1
        finally:
            del env
        if (i + 1) % 500 == 0:
            print(f"  ...{i+1}/{len(files)} hits={len(hits)}")
    res = {"scanned": len(files), "typeHist": dict(type_hist.most_common(40)),
           "errors": dict(errs), "hits": hits[:4000], "hitCount": len(hits)}
    outp = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\asset_scan_jp.json"
    with open(outp, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print("scanned", len(files), "hits", len(hits), "errors", dict(errs))
    print("types:", type_hist.most_common(15))
    # 按 bundle 聚合命中
    agg = collections.Counter((h["pkg"], h["bundle"], h["size"]) for h in hits)
    for (pkg, b, s), c in agg.most_common(25):
        print(f"  HIT {pkg}/{b} {s/1024:.0f}KB assets={c}")
    # 名字样本
    seen = set()
    for h in hits:
        k = (h["type"], h["name"])
        if k in seen:
            continue
        seen.add(k)
        if len(seen) > 60:
            break
        print("   name:", h["type"], "|", h["name"], "|", h["pkg"], h["bundle"])
    print("out=", outp)

main()
