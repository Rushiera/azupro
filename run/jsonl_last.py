# -*- coding: utf-8 -*-
"""打印 jsonl 最后 n 行原文（截断长字段）。用法：py-run jsonl_last.py <jsonl> [n]"""
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

path = sys.argv[1]
n = int(sys.argv[2]) if len(sys.argv) > 2 else 3
lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
for line in lines[-n:]:
    print(line[:1500])
