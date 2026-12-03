# -*- coding: utf-8 -*-
"""读 Player-prev.log（上一轮）搜 get-auth / RES / login"""
import re

P = r"C:\Users\e-hen\AppData\LocalLow\YostarJP\AzurPromiliaJP\Player-prev.log"
with open(P, "r", encoding="utf-8", errors="replace") as f:
    lines = f.readlines()

pat = re.compile(r'get-auth|user/login|RES DATA|RES CODE|RES MSG|send-code|Auth|Login|login|Code', re.I)
hits = [(i + 1, ln.rstrip()[:400]) for i, ln in enumerate(lines) if pat.search(ln)]
print("total", len(lines), "hits", len(hits))
for n, t in hits[-120:]:
    print(n, t)
