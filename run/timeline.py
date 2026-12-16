# -*- coding: utf-8 -*-
"""打印 probe_requests.jsonl 的时间线（t 前缀过滤）。用法: py timeline.py 2026-12-03T01:16"""
import json
import sys

P = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\probe_requests.jsonl"
pref = sys.argv[1] if len(sys.argv) > 1 else "2026-12-03T01:16"

for ln in open(P, "r", encoding="utf-8", errors="replace"):
    ln = ln.strip()
    if not ln:
        continue
    try:
        r = json.loads(ln)
    except Exception:
        continue
    if not r.get("t", "").startswith(pref) and r.get("t", "") < pref:
        continue
    body = (r.get("body_head") or "").replace("\n", " ")[:300]
    line = "%s %s %s | %s" % (r.get("t"), r.get("method"), r.get("path"), body)
    sys.stdout.write(line.encode("ascii", "replace").decode("ascii") + "\n")
