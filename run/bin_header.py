# -*- coding: utf-8 -*-
"""只读：打印二进制文件头 128 字节。"""
import struct
import sys

path = sys.argv[1]
with open(path, "rb") as f:
    head = f.read(128)
print("path:", path)
print("hex:", head[:64].hex(" "))
print("u32:", [hex(x) for x in struct.unpack("<16I", head[:64])])
print("standard magic:", (0xFAB11BAF).to_bytes(4, "little").hex(" "))
