# -*- coding: utf-8 -*-
"""k91：按 index 取 IL2CPP stringLiteral 原文。

用法：python k91_lit_get.py <metadata> <index> [index...]
判据：编码假设 = type 在 bit29..31，index 在 (value & 0x1FFFFFFE)>>1。
"""
import struct
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

path = sys.argv[1]
wants = [int(x, 0) for x in sys.argv[2:]]

with open(path, "rb") as fh:
    data = fh.read()

sl_off, sl_size, sld_off, _sld_size = struct.unpack_from("<4i", data, 8)
count = sl_size // 8
print("literals =", count)

for idx in wants:
    if idx < 0 or idx >= count:
        print("index %d out of range" % idx)
        continue
    base = sl_off + idx * 8
    length, data_index = struct.unpack_from("<II", data, base)
    start = sld_off + data_index
    blob = data[start:start + length]
    try:
        s = blob.decode("utf-8")
        shown = s
    except UnicodeDecodeError:
        shown = repr(blob)
    print("#%d len=%d  %s" % (idx, length, shown))


def decode(v):
    t = (v & 0xE0000000) >> 29
    i = (v & 0x1FFFFFFE) >> 1
    return t, i


if wants and wants[0] < 0:
    pass
