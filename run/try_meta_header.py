# -*- coding: utf-8 -*-
"""只读：尝试用已知 magic+version 推导 metadata 头的 8 字节 XOR key，并检查解出的字段是否像偏移。"""
import struct
import sys

path = sys.argv[1]
data = open(path, "rb").read(256)
size = 55578624
enc = data[:8]
for ver in range(24, 33):
    plain = struct.pack("<I", 0xFAB11BAF) + struct.pack("<I", ver)
    key = bytes(a ^ b for a, b in zip(enc, plain))
    dec = bytes(data[i] ^ key[i % 8] for i in range(128))
    u32 = struct.unpack("<32I", dec)
    plausible = sum(1 for x in u32[2:20] if 0 < x < size)
    print("ver=%d key=%s plausible=%d/18" % (ver, key.hex(), plausible))
    print("   ", [hex(x) for x in u32[:20]])
