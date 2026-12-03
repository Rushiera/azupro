# -*- coding: utf-8 -*-
"""只读：在 resources.assets 原始字节里搜语言相关字符串（ASCII/UTF-8），
并在 AzurPromiliaJP_Data 的明文小文件里搜同名关键词。"""
import pathlib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

DATA = pathlib.Path(r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data")
NEEDLES = [
    b"APP_CLIENT_LANG",
    b"YoSDK_InitInfo",
    b"Current_Area_Key",
    b"YoSDK_CommonInfo",
    b"i18n_language",
    b"systemLanguage",
    b"SystemLanguage",
    b"supportedLanguage",
]

raw = (DATA / "resources.assets").read_bytes()
print("== resources.assets (%d bytes) ==" % len(raw))
for nd in NEEDLES:
    idxs = []
    i = 0
    while True:
        j = raw.find(nd, i)
        if j < 0:
            break
        idxs.append(j)
        i = j + 1
        if len(idxs) >= 8:
            break
    print("  %-22s hits=%d%s" % (nd.decode(), len(idxs), (" first=%s" % idxs[:4]) if idxs else ""))

print("\n== AzurPromiliaJP_Data plain files (<2MB) ==")
cnt = 0
for p in DATA.rglob("*"):
    if not p.is_file():
        continue
    try:
        if p.stat().st_size > 2 * 1024 * 1024:
            continue
    except OSError:
        continue
    if p.suffix.lower() in (".assets", ".dll", ".exe", ".resS", ".resource"):
        continue
    try:
        b = p.read_bytes()
    except OSError:
        continue
    for nd in NEEDLES:
        if nd in b:
            print("  HIT %s :: %s" % (p.relative_to(DATA), nd.decode()))
            cnt += 1
print("plain_hits=%d" % cnt)
