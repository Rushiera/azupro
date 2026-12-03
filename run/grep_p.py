# -*- coding: utf-8 -*-
"""Player.log 关键词提取（只读取证）：grep_p.py <kw-regex> [tailN]"""
import sys, re

P = r"C:\Users\e-hen\AppData\LocalLow\YostarJP\AzurPromiliaJP\Player.log"
kw = sys.argv[1] if len(sys.argv) > 1 else "login|Login"
tail = int(sys.argv[2]) if len(sys.argv) > 2 else 60
pat = re.compile(kw)
with open(P, "r", encoding="utf-8", errors="replace") as f:
    lines = f.readlines()
hits = [(i + 1, ln.rstrip()[:280]) for i, ln in enumerate(lines) if pat.search(ln)]
print("total_lines=%d hits=%d" % (len(lines), len(hits)))
for n, t in hits[-tail:]:
    print(n, t)
