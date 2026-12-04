# -*- coding: utf-8 -*-
"""k92：dump 0x80 起解出的 853 字节 blocksInfo（看清真结构）。

用法：python k92_bi_dump.py <bundle> [start_hex] [cs] [us]
"""
import struct
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import lz4.block

path = sys.argv[1]
st = int(sys.argv[2], 16) if len(sys.argv) > 2 else 0x80
cs = int(sys.argv[3]) if len(sys.argv) > 3 else 417
us = int(sys.argv[4]) if len(sys.argv) > 4 else 853

with open(path, "rb") as fh:
    data = fh.read()

blob = data[st:st + cs]
plain = lz4.block.decompress(blob, uncompressed_size=us)
print("start=0x%x cs=%d -> plain=%d  nonzero=%d" % (st, cs, len(plain), sum(1 for b in plain if b)))

for base in range(0, min(len(plain), 0x100), 16):
    chunk = plain[base:base + 16]
    print("  %04x  %-47s  %s" % (base, " ".join("%02x" % c for c in chunk),
                                 "".join(chr(c) if 32 <= c < 127 else "." for c in chunk)))

print("tail 0x%x..:" % (len(plain) - 0x40))
for base in range(max(0, len(plain) - 0x40), len(plain), 16):
    chunk = plain[base:base + 16]
    print("  %04x  %-47s  %s" % (base, " ".join("%02x" % c for c in chunk),
                                 "".join(chr(c) if 32 <= c < 127 else "." for c in chunk)))

for off in (0, 4, 8, 12, 16, 20):
    if off + 4 <= len(plain):
        v = struct.unpack_from(">i", plain, off)[0]
        print("  u32 BE @0x%02x = %d" % (off, v))
