# -*- coding: utf-8 -*-
"""只读：暴力尝试 string table base，搜索 (nameIndex, namespaceIndex) 对。"""
import struct

P = r"D:\Mau\WorkSpace\azupro\raw\azupro\dump\region_7C400000.bin"
data = open(P, "rb").read()


def find_pair(name_abs, ns_abs):
    hits = []
    for base in range(0x2E0000, 0x340000, 0x100):
        ni = name_abs - base
        si = ns_abs - base
        if not (0 <= ni < 0x800000 and 0 <= si < 0x800000):
            continue
        pat = struct.pack("<II", ni, si)
        i = data.find(pat)
        if i >= 0:
            hits.append((base, i, ni, si))
    return hits


for label, name_abs, ns_abs in (
    ("QuickStartRuntime", 0x9AEE14, 0x9AECE9),
    ("QuickStartPrefsKeys", 0x9AECD5, 0x9AECE9),
):
    hits = find_pair(name_abs, ns_abs)
    print(label, "hits", len(hits))
    for h in hits[:10]:
        print("  base=0x%X at=0x%X ni=0x%X si=0x%X" % h)
