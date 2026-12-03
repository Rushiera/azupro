# -*- coding: utf-8 -*-
"""只读：在 LocalLow Player.log 中按关键词提取命中行。"""
import re

P = r"C:\Users\e-hen\AppData\LocalLow\YostarJP\AzurPromiliaJP\Player.log"
PAT = re.compile(r"QuickStart|Bypass|DirectSmall|LaunchOption|launch|Stamp|versionType|JobPackClose", re.I)

with open(P, "r", encoding="utf-8", errors="replace") as f:
    lines = f.readlines()
hits = [(i + 1, ln.rstrip()) for i, ln in enumerate(lines) if PAT.search(ln)]
print("lines=%d hits=%d" % (len(lines), len(hits)))
for n, t in hits[-120:]:
    print(n, t[:400])
