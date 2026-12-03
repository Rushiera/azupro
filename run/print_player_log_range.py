# -*- coding: utf-8 -*-
"""只读：按行号区间打印 LocalLow Player.log。"""
import sys

P = r"C:\Users\e-hen\AppData\LocalLow\YostarJP\AzurPromiliaJP\Player.log"
start = int(sys.argv[1]) if len(sys.argv) > 1 else 1
end = int(sys.argv[2]) if len(sys.argv) > 2 else 200
with open(P, "r", encoding="utf-8", errors="replace") as f:
    lines = f.readlines()
for i in range(start - 1, min(end, len(lines))):
    print("%d %s" % (i + 1, lines[i].rstrip()[:500]))
