# -*- coding: utf-8 -*-
"""在指定包的 .r 里做 needle 扫描（内容级），用于找明文路径 / 表数据。

用法：py-run k118_needle_pkg.py <包名> <needle1> [needle2 ...]
"""
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res"
pkg = sys.argv[1]
needles = [a.encode() for a in sys.argv[2:]] or [b"Config/Table"]

d = os.path.join(BASE, pkg)
files = sorted(f for f in os.listdir(d) if f.endswith(".r"))
print("pkg=%s files=%d needles=%r" % (pkg, len(files), needles), flush=True)
for f in files:
    p = os.path.join(d, f)
    size = os.path.getsize(p)
    found = []
    with open(p, "rb") as fh:
        prev = b""
        while True:
            chunk = fh.read(8 << 20)
            if not chunk:
                break
            buf = prev + chunk
            for nd in needles:
                i = buf.find(nd)
                while i >= 0:
                    found.append((nd.decode(), i, buf[max(0, i - 40):i + 60]))
                    i = buf.find(nd, i + 1)
            prev = buf[-64:]
    if found:
        print("HIT %s size=%d hits=%d" % (f, size, len(found)), flush=True)
        for nd, at, ctx in found[:3]:
            pr = "".join(chr(c) if 32 <= c < 127 else "." for c in ctx)
            print("   %r @%d |%s|" % (nd, at, pr), flush=True)
