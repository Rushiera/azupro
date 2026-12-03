# -*- coding: utf-8 -*-
"""打印 gate_server.jsonl 里某时间前缀的记录全文（含 hex），用于头部布局比对。

用法：py-run gate_hex.py <jsonl> <t_prefix> [limit]
"""
import json
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

path, pref = sys.argv[1], sys.argv[2]
limit = int(sys.argv[3]) if len(sys.argv) > 3 else 6
n = 0
for line in open(path, encoding="utf-8", errors="replace"):
    if pref not in line:
        continue
    try:
        r = json.loads(line)
    except Exception:
        continue
    if "hex" not in r:
        continue
    h = r["hex"]
    print("t=%s ev=%s len=%s hexlen=%d" % (r.get("t"), r.get("ev"), r.get("len"), len(h) // 2))
    # 前 16 字节按字段拆
    b = bytes.fromhex(h)
    print("  head16=%s" % b[:16].hex())
    print("  full=%s" % h[:1200])
    n += 1
    if n >= limit:
        break
print("== printed=%d" % n)
