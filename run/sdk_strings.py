# -*- coding: utf-8 -*-
"""GameAssembly 里 SDK 登录相关字符串（路径 / 字段）"""
import re, json

P = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\GameAssembly.dll"
OUT = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\sdk_strings.json"
data = open(P, "rb").read()

pats = [b"/login", b"/account", b"/oauth", b"/pc/", b"/token", b"/user/", b"R_CODE",
        b"TriggerBeginLogin", b"GetLoginUrl", b"loginUrl", b"LoginUrl", b"/auth",
        b"username", b"passwd", b"password", b"accountName", b"access_token", b"refresh_token"]
res = {}
for p in pats:
    hits = []
    start = 0
    while True:
        i = data.find(p, start)
        if i < 0:
            break
        a = max(0, i - 120)
        b = min(len(data), i + 200)
        seg = data[a:b]
        txt = "".join(chr(c) if 32 <= c < 127 else "." for c in seg)
        hits.append({"off": i, "ctx": txt})
        start = i + 1
        if len(hits) >= 6:
            break
    res[p.decode()] = hits

json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for k, v in res.items():
    print("=" * 20, k, len(v))
    for h in v[:3]:
        print(" ", h["off"], h["ctx"][:260])
