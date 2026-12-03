# -*- coding: utf-8 -*-
"""Player.log 关键词提取（只读取证）"""
import re, json

P = r"C:\Users\e-hen\AppData\LocalLow\YostarJP\AzurPromiliaJP\Player.log"
with open(P, "r", encoding="utf-8", errors="replace") as f:
    lines = f.readlines()

kw = re.compile(r'getcdn|version|Version|Exception|exception|error|Error|fail|Fail|HTTP|BestHTTP|timeout|Timeout|Deserialize|parse', re.I)
hits = []
for i, ln in enumerate(lines):
    if kw.search(ln):
        hits.append((i + 1, ln.rstrip()[:300]))

print(json.dumps({"total_lines": len(lines), "hits": len(hits)}, ensure_ascii=False))
for n, t in hits[-120:]:
    print(n, t)
