# -*- coding: utf-8 -*-
"""任意文件区间 hexdump：hexdump_at.py <path> [off=0] [n=64]"""
import sys

p = sys.argv[1]
off = int(sys.argv[2], 0) if len(sys.argv) > 2 else 0
n = int(sys.argv[3], 0) if len(sys.argv) > 3 else 64
with open(p, "rb") as f:
    f.seek(off)
    b = f.read(n)
print("file=%s off=0x%x n=%d got=%d" % (p, off, n, len(b)))
for i in range(0, len(b), 16):
    chunk = b[i:i + 16]
    hexs = " ".join("%02x" % x for x in chunk)
    text = "".join(chr(x) if 32 <= x < 127 else "." for x in chunk)
    print("%08x  %-47s  %s" % (off + i, hexs, text))
