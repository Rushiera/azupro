# -*- coding: utf-8 -*-
"""关掉 SDK 网络检测（Auto/Manual_Detect_Enable 1→0，等长）"""
import os, json, hashlib

RA = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\resources.assets"
BAK = r"D:\Mau\WorkSpace\azupro\raw\azupro\vendor-backup\resources.assets.orig"

def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()

data = bytearray(open(RA, "rb").read())
before = len(data)
reps = []
for old, new in [
    (b'"Auto_Detect_Enable": 1', b'"Auto_Detect_Enable": 0'),
    (b'"Manual_Detect_Enable": 1', b'"Manual_Detect_Enable": 0'),
]:
    n = data.count(old)
    data = bytearray(bytes(data).replace(old, new))
    reps.append({"old": old.decode(), "count": n})

assert len(data) == before
open(RA, "wb").write(bytes(data))
print(json.dumps({
    "size": len(data), "reps": reps,
    "sha256": sha(RA),
    "backup_sha256": sha(BAK),
}, indent=1))
