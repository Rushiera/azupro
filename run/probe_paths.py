# -*- coding: utf-8 -*-
"""probe_requests.jsonl 路径清单：去重计数 + 尾部明细。

用法：py-run probe_paths.py <jsonl> [tail_n]
"""
import json
import sys
from collections import Counter

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

path = sys.argv[1]
tail_n = int(sys.argv[2]) if len(sys.argv) > 2 else 8
rows = []
for line in open(path, encoding="utf-8", errors="replace"):
    try:
        rows.append(json.loads(line))
    except Exception:
        continue
cnt = Counter(r.get("path", "?") for r in rows)
print("total=%d distinct=%d" % (len(rows), len(cnt)))
for p, c in cnt.most_common(20):
    print("  %4d  %s" % (c, p[:120]))
print("-- tail %d" % tail_n)
for r in rows[-tail_n:]:
    print("  %s %s len=%s" % (r.get("t"), r.get("path", "?")[:100], r.get("body_len")))
