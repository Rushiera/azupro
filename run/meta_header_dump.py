# -*- coding: utf-8 -*-
"""只读：打印 metadata 头前 0x100 字节的 32 位值。"""
import struct
import sys

P = r"D:\Mau\WorkSpace\azupro\raw\azupro\dump\region_7C400000.bin"
data = open(P, "rb").read(0x100)
for i in range(0, len(data), 4):
    v = struct.unpack_from("<I", data, i)[0]
    print("0x%03X  %10d  0x%08X" % (i, v, v))
