# -*- coding: utf-8 -*-
"""在 Il2CppDumper 的 stringliteral.json 里搜关键词（找表资源逻辑名 / 加载路径字符串）。

用法：py-run k100_strlit_search.py "table" "td_" "assets_resources_table"
判据：命中串原样打印（带 index），用于判断 YooAsset 加载表时用的 location 形态。
"""
import json
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

P = r"D:\Mau\WorkSpace\azupro\raw\azupro\raw\external\il2cppdumper\stringliteral.json"
kws = [a.lower() for a in sys.argv[1:]] or ["table"]

with open(P, "r", encoding="utf-8") as f:
    data = json.load(f)

items = []
if isinstance(data, list):
    for i, v in enumerate(data):
        if isinstance(v, str):
            items.append((i, v))
        elif isinstance(v, dict):
            s = v.get("value") or v.get("string") or ""
            items.append((v.get("index", i), s))
elif isinstance(data, dict):
    for k, v in data.items():
        if isinstance(v, dict):
            v = v.get("value") or v.get("string") or ""
        items.append((k, v if isinstance(v, str) else str(v)))

print("total_strings=%d" % len(items), flush=True)

for kw in kws:
    hits = [(i, s) for i, s in items if kw in s.lower()]
    print("\n=== kw=%r hits=%d" % (kw, len(hits)), flush=True)
    for i, s in hits[:60]:
        print("  [%s] %r" % (i, s[:160]), flush=True)
    if len(hits) > 60:
        print("  ... (%d more)" % (len(hits) - 60), flush=True)

# 全局分布：d_assets_ 前缀条数 + 常见资源后缀
pref = [s for _, s in items if s.lower().startswith("d_assets_")]
print("\n=== d_assets_* count=%d" % len(pref), flush=True)
for s in pref[:20]:
    print("  %r" % s[:160], flush=True)

ext = {}
for _, s in items:
    m = re.search(r"\.([a-z0-9]{2,6})$", s)
    if m:
        ext[m.group(1)] = ext.get(m.group(1), 0) + 1
print("\n=== top extensions:", sorted(ext.items(), key=lambda x: -x[1])[:20], flush=True)
