# -*- coding: utf-8 -*-
"""resources.assets 中域名上下文（判断配置结构）"""
import re, json

P = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\resources.assets"
OUT = r"D:\Mau\WorkSpace\azupro\raw\azupro\baseline\azupro_resources_urls_ctx.json"

data = open(P, "rb").read()
url_re = re.compile(rb'https?://[A-Za-z0-9\-\._~:/?#\[\]@!$&()*+,;=%]{4,160}')
seen = set()
ctxs = []
for m in url_re.finditer(data):
    u = m.group().decode("latin-1")
    if u in seen:
        continue
    if any(x in u for x in ("w3.org", "adobe.com", "apache.org", "opensource.org", "google.com", "unityproxima", "discord.gg", "hanyi.com")):
        continue
    seen.add(u)
    a = max(0, m.start() - 400)
    b = min(len(data), m.end() + 400)
    seg = data[a:b]
    # 尽可能按 printable 展示
    txt = "".join(chr(c) if 32 <= c < 127 else ("." if c < 32 else "?") for c in seg)
    ctxs.append({"url": u, "offset": m.start(), "ctx": txt})

json.dump(ctxs, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for c in ctxs:
    print("=" * 30, c["url"], "@", c["offset"])
    print(c["ctx"][:900])
