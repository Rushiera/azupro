# -*- coding: utf-8 -*-
"""读 bundle_names.jsonl 做分组统计 + 关键词筛选（TD 表候选）。

输入：run/bundle_names.jsonl（scan_bundle_names.py 产物）
输出：
  1) 按 ab 名第 3 段（d_assets_resourcesassets_<X>_ / d_sh_assets_arts_<X>_）分类的包数 / 字节
  2) 关键词命中清单（config / table / lang / text / program / data / lua）
  3) MonoBehaviour 密集但体量小的包（表数据典型形态）

用法：py-run bundle_index_report.py [关键词...]
判据：候选清单每行可点开；命中数应远小于 9,263（否则关键词不够狠）。
"""
import json
import os
import sys
from collections import Counter, defaultdict

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

J = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\bundle_names.jsonl"
KWS = sys.argv[1:] or ["config", "table", "lang", "text", "program", "lua"]

recs = []
with open(J, "r", encoding="utf-8") as f:
    for line in f:
        line = line.strip()
        if line:
            recs.append(json.loads(line))
print("records=%d  err=%d" % (len(recs), sum(1 for r in recs if "err" in r)), flush=True)


def seg(ab):
    """取 ab 名里第 3 段（前两段是 d_assets / d_sh_assets 之类）。"""
    p = ab.split("_")
    if len(p) >= 3:
        return "_".join(p[:3])
    return ab or "(empty)"


c = Counter()
sz = defaultdict(int)
for r in recs:
    k = seg(r.get("ab", ""))
    c[k] += 1
    sz[k] += r.get("size", 0)
print("\n== 前缀分组（按包数） ==", flush=True)
for k, n in c.most_common(40):
    print("  %-42s %5d 包  %8.2f MB" % (k, n, sz[k] / 1048576.0), flush=True)

print("\n== 关键词命中 ==", flush=True)
for kw in KWS:
    hits = [r for r in recs if kw.lower() in (r.get("ab") or "").lower()]
    tot = sum(r.get("size", 0) for r in hits)
    print("  %-10s %5d 包  %8.2f MB" % (kw, len(hits), tot / 1048576.0), flush=True)
    for r in sorted(hits, key=lambda x: -x.get("size", 0))[:12]:
        t = r.get("types") or {}
        print("      %9d  mb=%-4d %-50s %s"
              % (r.get("size", 0), t.get("MonoBehaviour", 0), r.get("file"), (r.get("ab") or "")[:120]), flush=True)
    if len(hits) > 12:
        print("      … 共 %d 条" % len(hits), flush=True)
