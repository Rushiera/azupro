# -*- coding: utf-8 -*-
"""把 gate_server.jsonl 里某条记录的 hex 落盘，便于结构分析。

用法：py-run gate_extract.py <jsonl> <t_prefix> <ev> <out_hexfile>
"""
import json
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

path, pref, ev, out = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
found = None
for line in open(path, encoding="utf-8", errors="replace"):
    if pref not in line:
        continue
    try:
        r = json.loads(line)
    except Exception:
        continue
    if r.get("ev") == ev and (r.get("hex") or r.get("payload")):
        found = r
        break
if not found:
    print("not found")
    sys.exit(1)
h = found.get("hex") or found.get("payload")
open(out, "w", encoding="utf-8").write(h)
print("ev=%s t=%s len=%s bytes=%d -> %s" % (found["ev"], found.get("t"), found.get("len"), len(h) // 2, out))
