# -*- coding: utf-8 -*-
"""Player.log 搜 get-auth / user/login / RES DATA"""
import re

P = r"C:\Users\e-hen\AppData\LocalLow\YostarJP\AzurPromiliaJP\Player.log"
with open(P, "r", encoding="utf-8", errors="replace") as f:
    lines = f.readlines()

pat = re.compile(r'get-auth|user/login|RES DATA|RES CODE|RES MSG|Response:|Request:', re.I)
hits = [(i + 1, ln.rstrip()[:360]) for i, ln in enumerate(lines) if pat.search(ln)]
print("total", len(lines), "hits", len(hits))
for n, t in hits[-100:]:
    print(n, t)
