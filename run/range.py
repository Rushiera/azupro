# -*- coding: utf-8 -*-
"""Player.log 行区间读取：range.py <start> <end>"""
import sys

P = r"C:\Users\e-hen\AppData\LocalLow\YostarJP\AzurPromiliaJP\Player.log"
s = int(sys.argv[1])
e = int(sys.argv[2])
with open(P, "r", encoding="utf-8", errors="replace") as f:
    lines = f.readlines()
s = max(1, s)
e = min(len(lines), e)
for i in range(s - 1, e):
    print(i + 1, lines[i].rstrip()[:300])
