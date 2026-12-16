# -*- coding: utf-8 -*-
"""只读：在 metadata dump 中按 nameIndex(+namespaceIndex) 定位 Il2CppTypeDefinition 候选。"""
import struct
import sys

PATH = r"D:\Mau\WorkSpace\azupro\raw\azupro\dump\region_7C400000.bin"
data = open(PATH, "rb").read()


def find_pattern(name_off, ns_off=None):
    if ns_off is None:
        pat = struct.pack("<I", name_off)
    else:
        pat = struct.pack("<I", name_off) + struct.pack("<I", ns_off)
    out = []
    start = 0
    while True:
        i = data.find(pat, start)
        if i < 0:
            break
        out.append(i)
        start = i + 1
    return out


def dump_at(i, count=24):
    print("== @0x%X ==" % i)
    vals = struct.unpack_from("<%dI" % count, data, i)
    for k, v in enumerate(vals):
        print("  +0x%02X  %10d  (0x%08X)" % (k * 4, v, v))
    print("  tail16:", struct.unpack_from("<8H", data, i + 16 * 4))


if __name__ == "__main__":
    name_off = int(sys.argv[1], 0)
    ns_off = int(sys.argv[2], 0) if len(sys.argv) > 2 else None
    hits = find_pattern(name_off, ns_off)
    print("hits=%d %s" % (len(hits), [hex(x) for x in hits]))
    for h in hits[:8]:
        dump_at(h)
