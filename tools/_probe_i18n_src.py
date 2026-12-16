# -*- coding: utf-8 -*-
"""临时探针：数据集本地化来源结构。"""
import json, os

R = r"D:\Mau\WorkSpace\azupro\raw\azupro\tables"

for n in ("tables_index.json", "decoded-sources.json"):
    p = os.path.join(R, n)
    print("==", n, os.path.getsize(p))
    with open(p, encoding="utf-8") as f:
        d = json.load(f)
    if isinstance(d, dict):
        print("  keys =", list(d.keys())[:20])
        for k, v in d.items():
            s = json.dumps(v, ensure_ascii=False) if not isinstance(v, (int, float, str)) else repr(v)
            print(f"  {k}: {s[:300]}")
    else:
        print("  list len =", len(d), "sample =", json.dumps(d[:2], ensure_ascii=False)[:400])
