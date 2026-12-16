# -*- coding: utf-8 -*-
"""扫 asar 提取物里的域名/端点（排除 node_modules 噪音）"""
import os, re, json

BASE = r"D:\Mau\WorkSpace\azupro\raw\azupro\baseline\asar"
OUT = r"D:\Mau\WorkSpace\azupro\raw\azupro\baseline\azupro_asar_domains.json"

url_re = re.compile(r'(?:https?|wss?)://[A-Za-z0-9\-\._~:/?#\[\]@!$&()*+,;=%]{4,200}')
dom_re = re.compile(r'\b[a-z][a-z0-9\-]{1,62}(?:\.[a-z0-9\-]{1,62}){1,5}\.(?:com|net|org|jp|cn|io|gg|co|tv|app|games|tech|dev|xyz|top|site|online|cloud|me|info|biz|cc|su|ru|kr|tw|hk|sg|uk|de|fr|eu|us|asia)\b', re.I)
BAD = (".dll", ".exe", ".json", ".dat", ".pak", ".assets", ".rs", ".bytes", ".txt", ".png", ".jpg",
       ".wav", ".bank", ".bundle", ".ress", ".manifest", ".meta", ".xml", ".log", ".cfg",
       ".ini", ".sys", ".bin", ".so", ".map", ".js", ".css", ".html")
WHITE_NOISE = {"w3.org", "schemas.microsoft.com", "electronjs.org", "github.com", "npmjs.com",
               "nodejs.org", "vuejs.org", "typescriptlang.org", "json-schema.org"}

hits = {}
for dp, dn, fns in os.walk(BASE):
    if "node_modules" in dp:
        continue
    for fn in fns:
        p = os.path.join(dp, fn)
        rel = os.path.relpath(p, BASE).replace("\\", "/")
        try:
            with open(p, "r", encoding="utf-8", errors="replace") as f:
                s = f.read()
        except OSError:
            continue
        us = set(u for u in url_re.findall(s) if len(u) < 220)
        ds = set()
        for d in dom_re.findall(s):
            dl = d.lower()
            if any(dl.endswith(b) or b in dl for b in BAD):
                continue
            if dl in WHITE_NOISE:
                continue
            ds.add(dl)
        if us or ds:
            hits[rel] = {"urls": sorted(us)[:80], "domains": sorted(ds)[:80]}

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(hits, f, ensure_ascii=False, indent=1)

for k in sorted(hits):
    v = hits[k]
    print("##", k)
    for u in v["urls"][:25]:
        print("   U", u)
    for d in v["domains"][:25]:
        print("   D", d)
