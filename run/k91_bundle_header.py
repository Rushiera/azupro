# -*- coding: utf-8 -*-
"""k91：实测 .r 包里 'UnityFS' 出现的位置（判 FileOffsetDecryption 的偏移常量）。

用法：python k91_bundle_header.py <dir> [max]   ; max=0 = 全部
判据：
  - 若 UnityFS 恒在偏移 32 → FileOffset 模式（前 32 字节为自定义头，无 key）
  - 若 UnityFS 在 0 且字节乱 → XOR 模式（BundleStream.Read 的 ^0x40）
"""
import os
import sys
import glob
import collections

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

root = sys.argv[1]
maxn = int(sys.argv[2]) if len(sys.argv) > 2 else 200

files = sorted(glob.glob(os.path.join(root, "*.r")))
if maxn and maxn < len(files):
    files = files[:maxn]

offs = collections.Counter()
head_bytes = collections.Counter()
samples = []
zero32 = 0
for p in files:
    with open(p, "rb") as fh:
        b = fh.read(128)
    i = b.find(b"UnityFS")
    offs[i] += 1
    if len(b) >= 32:
        head_bytes[b[:8]] += 1
        if b[:32] == b"\x00" * 32:
            zero32 += 1
    if len(samples) < 4:
        samples.append((os.path.basename(p), os.path.getsize(p), b))

print("dir      =", root)
print("scanned  =", len(files))
print("UnityFS offset distribution =", dict(offs))
print("first8 distribution (top5)  =", head_bytes.most_common(5))
print("head32 all-zero count       =", zero32)
for name, size, b in samples:
    print("--- sample", name, "size", size)
    for base in range(0, min(len(b), 96), 16):
        chunk = b[base:base + 16]
        print("  %04x  %-47s  %s" % (base,
                                     " ".join("%02x" % c for c in chunk),
                                     "".join(chr(c) if 32 <= c < 127 else "." for c in chunk)))
