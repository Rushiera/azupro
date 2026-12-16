# -*- coding: utf-8 -*-
"""汇总 bundle_scan.jsonl：按 ab 前缀分组、找 table/mmap/bytes 线索、列 TextAsset 名。

用法：py-run k116_scan_stats.py [关键词]
"""
import json
import re
import sys
from collections import Counter

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

P = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\bundle_scan.jsonl"

recs = {}
with open(P, "r", encoding="utf-8") as f:
    for line in f:
        try:
            o = json.loads(line)
        except Exception:
            continue
        recs[o["bundle"]] = o

print("records=%d" % len(recs), flush=True)
skipped = sum(1 for r in recs.values() if r.get("skip"))
errs = sum(1 for r in recs.values() if r.get("err"))
print("skip_big=%d err=%d" % (skipped, errs), flush=True)

# ab 前缀分组（前 4 段）
pref = Counter()
for r in recs.values():
    ab = r.get("ab") or ""
    parts = ab.split("_")
    pref["_".join(parts[:5])] += 1
print("\n-- ab prefix top30 --", flush=True)
for k, v in pref.most_common(30):
    print("  %-60s %d" % (k[:60], v), flush=True)

kw = sys.argv[1].lower() if len(sys.argv) > 1 else "table"
hits = [(r.get("ab") or "", b) for b, r in recs.items() if kw in (r.get("ab") or "").lower()]
print("\n-- ab contains %r: %d --" % (kw, len(hits)), flush=True)
for ab, b in hits[:30]:
    print("  %s %s" % (b, ab[:110]), flush=True)

# 所有含 TextAsset 的包（按 TextAsset 数降序）
nt = [(r.get("ntext") or 0, b, (r.get("ab") or "")[:90], r.get("texts")) for b, r in recs.items() if (r.get("ntext") or 0) > 0]
nt.sort(reverse=True)
print("\n-- bundles with TextAsset: %d (top20) --" % len(nt), flush=True)
for n, b, ab, texts in nt[:20]:
    names = [t.get("name") for t in (texts or [])][:4]
    print("  n=%-3d %-28s %-60s %s" % (n, b, ab, names), flush=True)

# TextAsset 名里带 tabled 字样的
print("\n-- TextAsset names matching (td|table|bytes) --", flush=True)
cnt = 0
for b, r in recs.items():
    for t in (r.get("texts") or []):
        nm = (t.get("name") or "")
        if re.search(r"(?i)(^td|table|\.bytes)", nm):
            print("  %-26s %-40s len=%s" % (b, nm[:40], t.get("len")), flush=True)
            cnt += 1
            if cnt > 40:
                break
    if cnt > 40:
        break
print("total matched=%d" % cnt, flush=True)
