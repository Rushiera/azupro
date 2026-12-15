# -*- coding: utf-8 -*-
import json, sys, urllib.request
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
url = "https://raw.githubusercontent.com/X-Zero-L/AzurPromiliaData/main/JP/tables/abbys_buff.json"
req = urllib.request.Request(url, headers={"User-Agent": "curl/8"})
d = json.loads(urllib.request.urlopen(req, timeout=30).read())
print("keys:", list(d.keys()))
t = d.get("texts")
print("texts type:", type(t).__name__, "len:", len(t) if hasattr(t, "__len__") else None)
if isinstance(t, dict):
    ks = list(t.keys())[:5]
    for k in ks: print("  ", k, "->", str(t[k])[:80])
elif isinstance(t, list):
    print("  sample:", json.dumps(t[:3], ensure_ascii=False)[:400])
else:
    print(t)
