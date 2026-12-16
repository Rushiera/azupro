# -*- coding: utf-8 -*-
"""列出 bundle_scan 里 ab 为空 / 被 skip / 出错的 bundle（这些还没看内容）。

用法：py-run k129_unseen.py
"""
import json
import sys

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

print("total=%d" % len(recs), flush=True)
noab = [(b, r) for b, r in recs.items() if not r.get("ab")]
sk = [(b, r) for b, r in recs.items() if r.get("skip")]
err = [(b, r) for b, r in recs.items() if r.get("err")]

print("\n-- ab empty: %d --" % len(noab), flush=True)
for b, r in noab[:40]:
    print("  %-28s file=%s types=%s err=%s" % (b, r.get("file"), r.get("types"), r.get("err")), flush=True)

print("\n-- skipped: %d --" % len(sk), flush=True)
for b, r in sk[:40]:
    print("  %-28s file=%s" % (b, r.get("file")), flush=True)

print("\n-- err: %d --" % len(err), flush=True)
for b, r in err[:20]:
    print("  %-28s %s" % (b, r.get("err")), flush=True)
