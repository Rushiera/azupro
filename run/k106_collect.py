# -*- coding: utf-8 -*-
"""汇总 wlog*/*.jsonl 里的 done 记录 → 主 out.jsonl（去重），并打印命中摘要。

用法：py-run k106_collect.py <out.jsonl> <wlogDir>
摘要：
  - ab 名含 table/config/lang 的包
  - 含 TextAsset 的包（按最大 TextAsset 长度排序）
"""
import glob
import json
import os
import sys

OUT = sys.argv[1]
WD = sys.argv[2]

recs = {}
# 先读主文件
for p in [OUT] + sorted(glob.glob(os.path.join(WD, "w-*.jsonl"))):
    if not os.path.exists(p):
        continue
    with open(p, "r", encoding="utf-8") as f:
        for line in f:
            try:
                o = json.loads(line)
            except Exception:
                continue
            if o.get("phase") == "done":
                o = o["rec"]
            if isinstance(o.get("bundle"), str):
                recs[o["bundle"]] = o

with open(OUT, "w", encoding="utf-8") as f:
    for b, r in recs.items():
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

print("merged_records=%d -> %s" % (len(recs), OUT), flush=True)

tbl, cfg, ta = [], [], []
for b, r in recs.items():
    ab = (r.get("ab") or "").lower()
    if "table" in ab:
        tbl.append(r)
    if "config" in ab or "lang" in ab:
        cfg.append(r)
    if (r.get("ntext") or 0) > 0:
        ta.append(r)

print("\n== ab 含 'table': %d" % len(tbl), flush=True)
for r in tbl[:40]:
    print("  %s ab=%s ntext=%s texts=%s" % (r["bundle"], r.get("ab"), r.get("ntext"), r.get("texts")), flush=True)

print("\n== ab 含 'config'/'lang': %d" % len(cfg), flush=True)
for r in cfg[:20]:
    print("  %s ab=%s ntext=%s types=%s" % (r["bundle"], (r.get("ab") or "")[:100], r.get("ntext"), r.get("types")), flush=True)

ta.sort(key=lambda r: -max([t.get("len") or 0 for t in r.get("texts") or [{"len": 0}]]))
print("\n== 含 TextAsset 的包: %d（按最大 TextAsset 长度降序 top30）" % len(ta), flush=True)
for r in ta[:30]:
    t = r.get("texts") or []
    print("  %s ntext=%d maxlen=%d names=%s" % (
        r["bundle"], r.get("ntext"), max([x.get("len") or 0 for x in t] or [0]),
        [x.get("name") for x in t[:3]]), flush=True)
