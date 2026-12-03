# -*- coding: utf-8 -*-
"""体变换探针：对一段 hex 做周期性与变换假设检验。

检验项：
 1) 重复密钥 XOR 周期：对 L=1..64 统计 i 与 i+L 字节相等的比例（plaintext 多为 0 时，周期处显著偏高）
 2) 单字节 XOR：0..255 试 XOR，看结果能否完整解析为 protobuf
 3) 压缩：zlib / gzip / lzma / bz2 直接解

用法：py-run body_analyze.py <hexfile>
"""
import bz2
import gzip
import lzma
import sys
import zlib

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

data = bytes.fromhex(open(sys.argv[1], encoding="utf-8").read().strip())
if len(sys.argv) > 2:
    data = data[int(sys.argv[2]):]


def walk(b):
    i = 0
    n = 0
    while i < len(b):
        tag = b[i]
        i += 1
        fn, wt = tag >> 3, tag & 7
        if fn == 0 or wt in (6, 7):
            return False, n, "fn=%d wt=%d@%d" % (fn, wt, i - 1)
        if wt == 0:
            while i < len(b) and b[i] & 0x80:
                i += 1
            i += 1
        elif wt == 1:
            i += 8
        elif wt == 2:
            if i >= len(b):
                return False, n, "eof-len"
            ln = b[i]
            i += 1
            if ln & 0x80:
                return False, n, "longlen"
            i += ln
        elif wt == 5:
            i += 4
        else:
            return False, n, "wt%d@%d" % (wt, i - 1)
        if i > len(b):
            return False, n, "overrun@%d" % i
        n += 1
    return True, n, ""


print("len=%d" % len(data))
print("-- 周期（i vs i+L 相等比例，>0.30 视为可疑周期）")
for L in range(1, 65):
    same = sum(1 for i in range(len(data) - L) if data[i] == data[i + L])
    tot = len(data) - L
    r = same / tot if tot else 0
    if r > 0.30:
        print("   L=%2d  r=%.3f" % (L, r))

print("-- 单字节 XOR 找 protobuf 可解析")
hits = []
for k in range(256):
    ok, n, err = walk(bytes(c ^ k for c in data))
    if ok and n >= 2:
        hits.append((k, n))
print("   hits=%s" % (hits[:10] if hits else "none"))

print("-- 压缩")
for name, fn in (("zlib", zlib.decompress), ("gzip", gzip.decompress), ("lzma", lzma.decompress), ("bz2", bz2.decompress)):
    try:
        out = fn(data)
        print("   %s ok -> %d bytes %s" % (name, len(out), out[:24].hex()))
    except Exception as e:
        print("   %s no (%s)" % (name, type(e).__name__))

print("-- 头部 48 字节")
print("   %s" % data[:48].hex())
