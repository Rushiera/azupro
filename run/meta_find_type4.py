# -*- coding: utf-8 -*-
"""只读：对多组 (name_abs, ns_abs) 按差值搜索 type definition 候选。"""
import struct

P = r"D:\Mau\WorkSpace\azupro\raw\azupro\dump\region_7C400000.bin"
data = open(P, "rb").read()
NAMES = [0x9AEE14, 0x1FEB4EF, 0x1FEDB75]
NSS = [0x9AECE9, 0x1FEB4A5, 0x1FEB4D6]


def scan(diff, name_abs):
    hits = []
    for i in range(0, len(data) - 8, 4):
        v = struct.unpack_from("<I", data, i)[0]
        if v < diff:
            continue
        w = struct.unpack_from("<I", data, i + 4)[0]
        if w != v - diff:
            continue
        base = name_abs - v
        if 0 <= base < name_abs and base % 0x1000 == 0:
            hits.append((i, base, v, w))
    return hits


for name_abs in NAMES:
    for ns_abs in NSS:
        diff = name_abs - ns_abs
        if diff <= 0:
            continue
        hits = scan(diff, name_abs)
        print("name=0x%X ns=0x%X diff=0x%X hits=%d" % (name_abs, ns_abs, diff, len(hits)))
        for i, base, v, w in hits[:10]:
            print("  at=0x%X base=0x%X ni=0x%X ns=0x%X" % (i, base, v, w))
