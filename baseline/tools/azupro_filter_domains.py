# -*- coding: utf-8 -*-
"""从数据面扫描结果里过滤出非插件/非 Vuplex 的命中"""
import json

p = r"D:\Mau\WorkSpace\azupro\raw\azupro\baseline\azupro_data_domains.json"
d = json.load(open(p, encoding="utf-8"))
for k in sorted(d):
    if "/Plugins/" in k:
        continue
    v = d[k]
    print("##", k, v["size"])
    for u in v["urls"][:40]:
        print("   U", u)
    for x in v["key_domains"][:40]:
        print("   D", x)
