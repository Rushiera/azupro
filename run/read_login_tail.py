# -*- coding: utf-8 -*-
"""Player.log 最近登录相关（send-code / login）"""
import re

P = r"C:\Users\e-hen\AppData\LocalLow\YostarJP\AzurPromiliaJP\Player.log"
with open(P, "r", encoding="utf-8", errors="replace") as f:
    lines = f.readlines()

pat = re.compile(r'send-code|sendcode|SendCode|login|Login|verify|Verify|code|Code|email|Email|Account|R_CODE|ErrorCode|error', re.I)
hits = [(i + 1, ln.rstrip()[:400]) for i, ln in enumerate(lines) if pat.search(ln)]
print("total", len(lines), "hits", len(hits))
for n, t in hits[-80:]:
    print(n, t)
