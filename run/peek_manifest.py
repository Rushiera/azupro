# -*- coding: utf-8 -*-
"""看 YooAsset 的 PackageManifest 头部，判断结构（是否压缩/加密、字段布局）。

用法：py-run peek_manifest.py <pkg 名> [len]
判据：头 4 字节若是 ASCII（如 'YOO'）或小整数（表个数），可能未压缩；若高熵 → 压缩/加密。
"""
import os
import struct
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\.res"
pkg = sys.argv[1] if len(sys.argv) > 1 else "raw_streaming_package"
n = int(sys.argv[2]) if len(sys.argv) > 2 else 256

d = os.path.join(ROOT, pkg, "ManifestFiles")
cand = [f for f in os.listdir(d) if f.startswith("0release_") and f.endswith(".bytes")]
p = os.path.join(d, cand[0])
b = open(p, "rb").read()
print("file=%s  size=%d" % (p, len(b)))
print("head hex:", b[:n].hex())
print("head txt:", "".join(chr(c) if 32 <= c < 127 else "." for c in b[:n]))
print()
# 前 8 个 u32 / u16
for off in (0, 4, 8, 12, 16, 20, 24, 28):
    if off + 4 <= len(b):
        print("  u32@%-3d = %-12d  u16 = %s" % (off, struct.unpack_from("<I", b, off)[0],
                                                struct.unpack_from("<2H", b, off)))
# 可打印率
pr = sum(1 for c in b[:65536] if 32 <= c < 127) / float(min(65536, len(b)))
print("\nprintable(64K)=%.3f" % pr)
# 末尾 64 字节（hash / 版本串常在尾部）
print("tail hex:", b[-64:].hex())
print("tail txt:", "".join(chr(c) if 32 <= c < 127 else "." for c in b[-64:]))
