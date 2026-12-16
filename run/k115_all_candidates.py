# -*- coding: utf-8 -*-
"""从 bundle-index 生成「全部 bundle」候选表（给 k107 用）。

用法：py-run k115_all_candidates.py
产物：raw/bundle-index/all-bundles.json
"""
import json

IDX = r"D:\Mau\WorkSpace\azupro\raw\azupro\raw\bundle-index\default_package-nodes.json"
OUT = r"D:\Mau\WorkSpace\azupro\raw\azupro\raw\bundle-index\all-bundles.json"

with open(IDX, "r", encoding="utf-8") as f:
    idx = json.load(f)

rows = [{"bundle": b["bundle"], "decoded": b.get("decoded", 0),
         "nodes": len(b.get("nodes") or []),
         "has_res": any((n.get("name", "").endswith(".resS")) for n in (b.get("nodes") or []))}
        for b in idx["bundles"]]
with open(OUT, "w", encoding="utf-8") as f:
    json.dump(rows, f, ensure_ascii=False)

print("written %s  bundles=%d  with_res=%d" % (OUT, len(rows), sum(1 for r in rows if r["has_res"])))
