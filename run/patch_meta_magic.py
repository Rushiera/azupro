# -*- coding: utf-8 -*-
"""只读副本：把 metadata 头 8 字节改成标准 magic + version 31，试探 Il2CppDumper。"""
import struct

SRC = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\il2cpp_data\Metadata\global-metadata.dat"
DST = r"D:\Mau\WorkSpace\azupro\raw\azupro\dump\global-metadata.patched.dat"

with open(SRC, "rb") as f:
    data = bytearray(f.read())
data[0:4] = struct.pack("<I", 0xFAB11BAF)
data[4:8] = struct.pack("<I", 31)
with open(DST, "wb") as f:
    f.write(data)
print("written", DST, len(data))
