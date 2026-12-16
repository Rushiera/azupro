# -*- coding: utf-8 -*-
"""只读：按差值 0x12B 搜索 (nameIndex, namespaceIndex) 对，反推 string table base。"""
import struct

P = r"D:\Mau\WorkSpace\azupro\raw\azupro\dump\region_7C400000.bin"
data = open(P, "rb").read()
NAME_ABS = 0x9AEE14
NS_ABS = 0x9AECE9
DIFF = NAME_ABS - NS_ABS

hits = []
for i in range(0, len(data) - 8, 4):
    v = struct.unpack_from("<I", data, i)[0]
    w = struct.unpack_from("<I", data, i + 4)[0]
    if v >= DIFF and w == v - DIFF:
        base = NAME_ABS - v
        if 0 <= base < NAME_ABS and base % 0x100 == 0:
            hits.append((i, base, v, w))

print("hits", len(hits))
for i, base, v, w in hits[:80]:
    print("at=0x%X base=0x%X ni=0x%X ns=0x%X" % (i, base, v, w))
