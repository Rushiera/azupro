# -*- coding: utf-8 -*-
"""对 raw_nostreaming 的「二进制」文件试单字节 XOR 爆破 / LZ4 / gzip / zlib。

用法：py-run k123_xor_probe.py <文件名1> [文件名2 ...]（无参=抽 6 个）
"""
import gzip
import lz4.block
import os
import zlib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\Azimilia_placeholder"
BASE = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res\raw_nostreaming_package"


def pr(b):
    if not b:
        return 0.0
    return sum(1 for c in b if 9 <= c <= 13 or 32 <= c < 127) / len(b)


names = sys.argv[1:]
if not names:
    fs = sorted(f for f in os.listdir(BASE) if f.endswith(".r"))
    names = fs[::max(1, len(fs) // 6)][:6]

for f in names:
    p = os.path.join(BASE, f)
    with open(p, "rb") as fh:
        data = fh.read()
    print("\n== %s size=%d head=%r" % (f, len(data), data[:12]), flush=True)
    best = []
    for k in range(1, 256):
        d = bytes(c ^ k for c in data[:4096])
        best.append((pr(d), k, d[:40]))
    best.sort(reverse=True)
    for r, k, h in best[:3]:
        print("   xor key=0x%02X ratio=%.2f head=%r" % (k, r, h), flush=True)
    for name, fn in (("lz4", lambda b: lz4.block.decompress(b)),
                     ("gzip", gzip.decompress),
                     ("zlib", zlib.decompress)):
        try:
            d = fn(data)
            print("   %s ok len=%d head=%r" % (name, len(d), d[:40]), flush=True)
        except Exception as e:
            print("   %s fail %s" % (name, type(e).__name__), flush=True)
