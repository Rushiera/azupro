# -*- coding: utf-8 -*-
import os, struct, json
Y = r"D:\SteamLibrary\Game\YostarGames"
AP = os.path.join(Y, r"AZUPRO_JP_Gamelauncher\resources\app.asar")
p = AP
print("exists", os.path.exists(p), "size", os.path.getsize(p) if os.path.exists(p) else None)
with open(p, "rb") as f:
    head = f.read(96)
print("hex:", head.hex())
print("txt:", head.decode("latin-1", "replace").replace("\n", "\\n"))
if os.path.exists(p) and os.path.getsize(p) >= 16:
    sz1 = struct.unpack("<I", head[:4])[0]
    sz2 = struct.unpack("<I", head[4:8])[0]
    print("sz1", sz1, "sz2", sz2)
print("--- resources dir ---")
for fn in os.listdir(os.path.join(Y, r"AZUPRO_JP_Gamelauncher\resources")):
    fp = os.path.join(Y, r"AZUPRO_JP_Gamelauncher\resources", fn)
    print(fn, os.path.getsize(fp) if os.path.isfile(fp) else "<dir>")
