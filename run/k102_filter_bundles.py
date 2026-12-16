# -*- coding: utf-8 -*-
"""按目录面索引（bundle-index）筛候选 bundle。

判据：
  - 无 .resS node = 不含流数据（美术大资源多带 .resS）→ 配置/表/脚本类概率高
  - 按 size 分层（KB / MB / 10MB+）
用法：py-run k102_filter_bundles.py [--list-nores]
"""
import json
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

IDX = r"D:\Mau\WorkSpace\azupro\raw\azupro\raw\bundle-index\default_package-nodes.json"
D = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res\default_package"

with open(IDX, "r", encoding="utf-8") as f:
    idx = json.load(f)

bs = idx["bundles"]
print("bundles=%d nodes=%d decoded=%d" % (len(bs), idx.get("nodes"), idx.get("decoded_bytes")), flush=True)

nores = []
for b in bs:
    nodes = b.get("nodes") or []
    has_res = any((n.get("name", "").endswith(".resS")) for n in nodes)
    if not has_res:
        nores.append((b.get("decoded", 0), b["bundle"], len(nodes)))

nores.sort()
print("no_resS bundles=%d" % len(nores), flush=True)

buckets = [(0, 64 * 1024), (64 * 1024, 256 * 1024), (256 * 1024, 1024 * 1024),
           (1024 * 1024, 4 * 1024 * 1024), (4 * 1024 * 1024, 16 * 1024 * 1024), (16 * 1024 * 1024, 1 << 62)]
for lo, hi in buckets:
    v = [x for x in nores if lo <= x[0] < hi]
    print("  [%5.0fKB - %6.0fKB) n=%d" % (lo / 1024, hi / 1024, len(v)), flush=True)

print("\n-- samples (no_resS, 100KB-4MB) --", flush=True)
sel = [x for x in nores if 100 * 1024 <= x[0] < 4 * 1024 * 1024]
print("count=%d" % len(sel), flush=True)
for sz, name, nn in sel[:40]:
    p = os.path.join(D, name)
    fs = os.path.getsize(p) if os.path.exists(p) else -1
    print("  decoded=%9d file=%9d nodes=%d %s" % (sz, fs, nn, name), flush=True)

out = r"D:\Mau\WorkSpace\azupro\raw\azupro\raw\bundle-index\candidates-nores.json"
with open(out, "w", encoding="utf-8") as f:
    json.dump([{"bundle": n, "decoded": s, "nodes": c} for s, n, c in nores], f, ensure_ascii=False)
print("\nwritten", out)
