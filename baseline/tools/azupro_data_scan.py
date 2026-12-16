# -*- coding: utf-8 -*-
"""全 Data 面域名扫描（跳过 .r 资源包，扫所有配置/资源/元数据文件）"""
import os, re, json

ROOT = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP"
DATA = os.path.join(ROOT, "AzurPromiliaJP_Data")
OUT = r"D:\Mau\WorkSpace\azupro\raw\azupro\baseline"

url_re = re.compile(rb'(?:https?|wss?)://[A-Za-z0-9\-\._~:/?#\[\]@!$&()*+,;=%]{4,180}')
dom_re = re.compile(rb'\b[a-z][a-z0-9\-]{1,62}(?:\.[a-z0-9\-]{1,62}){1,5}\.(?:com|net|org|jp|cn|io|gg|co|tv|app|games|tech|dev|xyz|top|site|online|cloud|me|info|biz|cc|su|ru|kr|tw|hk|sg|uk|de|fr|eu|us|asia)\b')
KEY = re.compile(rb'yostar|yo-star|azur|promilia|manjuu|grpc|gateway|login|account|passport|oauth|sdk|api|version|cdn|log', re.I)
BAD = (b".dll", b".exe", b".json", b".dat", b".pak", b".assets", b".rs", b".bytes", b".txt",
       b".png", b".jpg", b".wav", b".bank", b".bundle", b".ress", b".manifest", b".meta",
       b".xml", b".log", b".cfg", b".ini", b".bin", b".so", b".pdb", b".map")

hits = {}
for dp, dn, fns in os.walk(DATA):
    if dp.endswith(".res"):
        dn[:] = []
        continue
    for fn in fns:
        if fn.lower().endswith(".r"):
            continue
        p = os.path.join(dp, fn)
        try:
            sz = os.path.getsize(p)
        except OSError:
            continue
        if sz > 120 * 1024 * 1024:
            continue
        try:
            with open(p, "rb") as f:
                data = f.read()
        except OSError:
            continue
        urls = set()
        for u in url_re.findall(data):
            if len(u) < 190:
                urls.add(u.decode("latin-1"))
        ds = set()
        for m in dom_re.findall(data):
            s = m.decode("latin-1")
            if any(x in s.encode() for x in BAD):
                continue
            if KEY.search(s.encode()):
                ds.add(s)
        if urls or ds:
            rel = os.path.relpath(p, ROOT).replace("\\", "/")
            hits[rel] = {"size": sz, "urls": sorted(urls)[:80], "key_domains": sorted(ds)[:80]}

with open(os.path.join(OUT, "azupro_data_domains.json"), "w", encoding="utf-8") as f:
    json.dump(hits, f, ensure_ascii=False, indent=1)

for k in sorted(hits):
    v = hits[k]
    print("##", k, v["size"])
    for u in v["urls"][:20]:
        print("   U", u)
    for d in v["key_domains"][:30]:
        print("   D", d)
