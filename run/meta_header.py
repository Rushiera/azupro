# -*- coding: utf-8 -*-
"""只读：打印 global-metadata.dat 头 128 字节 + 标准 magic 对比。"""
import struct

PATH = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\il2cpp_data\Metadata\global-metadata.dat"

with open(PATH, "rb") as f:
    head = f.read(128)

print("hex:", head[:64].hex(" "))
print("u32:", [hex(x) for x in struct.unpack("<16I", head[:64])])
print("standard magic 0xFAB11BAF little-endian bytes:", (0xFAB11BAF).to_bytes(4, "little").hex(" "))
