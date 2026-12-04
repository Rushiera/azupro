# -*- coding: utf-8 -*-
"""探 raw_nostreaming_package 文件的编码：XOR0x40 / LZ4 / zstd / 明文。

用法：py-run k121_nostream_probe.py [抽样数]
判据：能还原出可打印文本或 JSON 开头 = 找到解码方式。
"""
import lz4.block
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res\raw_nostreaming_package"
N = int(sys.argv[1]) if len(sys.argv) > 1 else 10


def printable_ratio(b):
    if not b:
        return 0.0
    return sum(1 for c in b if 9 <= c <= 13 or 32 <= c < 127) / len(b)


files = sorted(f for f in os.listdir(BASE) if f.endswith(".r"))
step = max(1, len(files) // N)
for f in files[::step][:N]:
    p = os.path.join(BASE, f)
    with open(p, "rb") as fh:
        data = fh.read()
    print("\n== %s size=%d head=%r" % (f, len(data), data[:16]), flush=True)
    x = bytes(c ^ 0x40 for c in data)
    print("   xor40 head=%r ratio=%.2f" % (x[:32], printable_ratio(x[:256])), flush=True)
    for name, fn in (("lz4-winning", lz4.block.decompress),
                     ("lz4", lz4.block.decompress)):
        for off in (0, 4):
            try:
                d = fn(data[off:])
                print("   %s@%d ok len=%d head=%r" % (name, off, len(d), d[:32]), flush=True)
            except Exception as e:
                pass
    # 尝试把前 4 字节当长度（LZ4 块头）
    try:
        us = int.from_bytes(data[:4], "little")
        if 0 < us < 100 << 20:
            d = lz4.block.decompress(data[4:], uncompressed_size=us)
            print("   lz4-sized ok len=%d head=%r" % (len(d), d[:40]), flush=True)
    except Exception:
        pass
