# -*- coding: utf-8 -*-
"""Player.log 指定区间（只读取证）"""
import sys

P = r"C:\Users\e-hen\AppData\LocalLow\YostarJP\AzurPromiliaJP\Player.log"
with open(P, "r", encoding="utf-8", errors="replace") as f:
    lines = f.readlines()

ranges = [(960, 1010), (1440, 1520), (2500, 2620), (2820, 2930)]
for a, b in ranges:
    print("=" * 20, a, b)
    for i in range(a - 1, min(b, len(lines))):
        print(i + 1, lines[i].rstrip()[:320])
