# -*- coding: utf-8 -*-
"""备份并替换 resources.assets（可回滚单文件）"""
import os, shutil, hashlib, json

RA = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\resources.assets"
PATCHED = r"D:\Mau\WorkSpace\azupro\raw\azupro\patch\resources.assets.patched"
BACKUP = r"D:\Mau\WorkSpace\azupro\raw\azupro\vendor-backup\resources.assets.orig"

def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()

os.makedirs(os.path.dirname(BACKUP), exist_ok=True)
h_orig = sha(RA)
h_patched = sha(PATCHED)
if not os.path.exists(BACKUP):
    shutil.copy2(RA, BACKUP)
h_backup = sha(BACKUP)
shutil.copy2(PATCHED, RA)
h_now = sha(RA)

print(json.dumps({
    "orig_sha256": h_orig,
    "patched_sha256": h_patched,
    "backup_sha256": h_backup,
    "now_sha256": h_now,
    "backup_is_orig": h_backup == h_orig,
    "replace_ok": h_now == h_patched,
    "sizes": {"orig": os.path.getsize(BACKUP), "now": os.path.getsize(RA)},
}, indent=1))
