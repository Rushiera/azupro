# -*- coding: utf-8 -*-
"""快扫：GameAssembly / Base.dll 里是否有 get-auth / user/login 字符串"""
import os, json

ROOT = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP"
files = ["GameAssembly.dll", "AzurPromiliaJPBase.dll", "AzurPromiliaJP.exe"]
pats = [b"get-auth", b"user/login", b"send-code", b"yostar/", b"OpenID", b"CheckAccount",
        b"LOGIN_UID", b"R_CODE", b"Auth", b"auth"]

for fn in files:
    p = os.path.join(ROOT, fn)
    data = open(p, "rb").read()
    hits = {}
    for pat in pats:
        idx = data.find(pat)
        cnt = 0
        start = 0
        while True:
            i = data.find(pat, start)
            if i < 0:
                break
            cnt += 1
            start = i + 1
        if cnt:
            hits[pat.decode("latin-1")] = cnt
    print(fn, len(data), json.dumps(hits, ensure_ascii=False))
    # 命中上下文样例
    for pat in pats:
        i = data.find(pat)
        if i >= 0:
            a = max(0, i - 100)
            b = min(len(data), i + 200)
            seg = data[a:b]
            txt = "".join(chr(c) if 32 <= c < 127 else "." for c in seg)
            print("  ", pat, "@", i, ":", txt[:280])
