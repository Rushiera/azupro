# -*- coding: utf-8 -*-
"""尾部事件摘要：只打关键字段，不打 hex（gate_server.jsonl / probe_requests.jsonl 通用）。

用法：py-run tail_events.py <jsonl> [n] [keyword]
keyword 给定时只保留含该串的行（在解析前过滤）。
"""
import json
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

path = sys.argv[1]
n = int(sys.argv[2]) if len(sys.argv) > 2 else 10
kw = sys.argv[3] if len(sys.argv) > 3 else ""

lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
sel = [l for l in lines if not kw or kw in l]
for line in sel[-n:]:
    try:
        r = json.loads(line)
    except Exception:
        print(line[:200])
        continue
    parts = []
    for k in ("t", "ev", "method", "path", "peer", "len", "flag", "msgId", "sn", "conv", "cmd", "plen", "una"):
        if k in r:
            parts.append("%s=%s" % (k, r[k]))
    print(" ".join(parts))
