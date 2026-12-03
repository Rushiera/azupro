# -*- coding: utf-8 -*-
"""只读：看 .r 文件前 96 字节（判断是否有 32 字节自定义头 / UnityFS 在哪个偏移）。"""
import pathlib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

PKG = pathlib.Path(r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res\default_package")
files = sorted([p for p in PKG.glob("*.r")], key=lambda p: p.stat().st_size)
picks = [files[0], files[len(files) // 2], files[-1]]
for p in picks:
    b = p.read_bytes()[:96]
    print("== %s (%d B)" % (p.name, p.stat().st_size))
    print("   hex:", b[:64].hex())
    print("   asc:", "".join(chr(c) if 32 <= c < 127 else "." for c in b[:64]))
    print("   UnityFS_at_0:", b[:7] == b"UnityFS", "| UnityFS_any:", b.find(b"UnityFS"))
