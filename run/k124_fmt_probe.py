# -*- coding: utf-8 -*-
"""对一个 raw 二进制文件做多格式解码试探（xor40 → lz4/deflate/zstd/brotli 等）。

用法：py-run k124_fmt_probe.py <文件名> [包名]
"""
import os
import sys
import zlib

import lz4.block

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res"
name = sys.argv[1]
pkg = sys.argv[2] if len(sys.argv) > 2 else "raw_nostreaming_package"
p = os.path.join(BASE, pkg, name)
data = open(p, "rb").read()
print("file=%s size=%d head=%s" % (name, len(data), data[:24].hex(" ")), flush=True)


def pr(b):
    return 0.0 if not b else sum(1 for c in b[:512] if 9 <= c <= 13 or 32 <= c < 127) / min(512, len(b))


cands = [("raw", data), ("xor40", bytes(c ^ 0x40 for c in data))]

for tag, buf in cands:
    # lz4 带 4 字节未压缩长度
    for extra in (0, 4, 8):
        if len(buf) <= extra:
            continue
        try:
            us = int.from_bytes(buf[:4], "little") if extra else 0
            d = lz4.block.decompress(buf[extra:], uncompressed_size=us) if us else lz4.block.decompress(buf[extra:])
            print("  [%s] lz4@%d ok len=%d ratio=%.2f head=%r" % (tag, extra, len(d), pr(d), d[:48]), flush=True)
        except Exception:
            pass
    for tag2, fn in (("deflate-raw", lambda b: zlib.decompress(b, -15)),
                     ("zlib", zlib.decompress),
                     ("gzip", lambda b: zlib.decompress(b, 16 + 15))):
        try:
            d = fn(buf)
            print("  [%s] %s ok len=%d ratio=%.2f head=%r" % (tag, tag2, len(d), pr(d), d[:48]), flush=True)
        except Exception:
            pass
    try:
        import zstandard
        for off in (0, 4):
            try:
                d = zstandard.ZstdDecompressor().decompress(buf[off:])
                print("  [%s] zstd@%d ok len=%d head=%r" % (tag, off, len(d), d[:48]), flush=True)
            except Exception:
                pass
    except ImportError:
        pass
    try:
        import brotli
        d = brotli.decompress(buf)
        print("  [%s] brotli ok len=%d head=%r" % (tag, len(d), d[:48]), flush=True)
    except Exception:
        pass

# 最后：xor40 后看是否像 UTF-16 / 是否含可打印长串
x = cands[1][1]
import re
runs = [m.group() for m in re.finditer(rb"[\x20-\x7e]{12,}", x)]
print("\nxor40 printable runs(>=12)=%d sample=%s" % (len(runs), runs[:5]), flush=True)
