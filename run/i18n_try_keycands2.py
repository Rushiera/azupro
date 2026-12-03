# -*- coding: utf-8 -*-
"""只读：扩展候选 keybytes —— .r 头部 16 字节 / .hash 文件 / .bytes / BuildinCatalog 等，验证 UnityCN decrypt_key。"""
import hashlib
import pathlib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

KEY_SIG = b"q.M*Q6M+G#`}`^<4"
DATA_SIG = bytes.fromhex("6aea96ac429d18518fb23d4ff7ac3e4f")
TARGET = b"UnityFS"
PKG = pathlib.Path(r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res\default_package")


def decrypt_key(kb):
    cipher = Cipher(algorithms.AES(kb), modes.ECB())
    enc = cipher.encryptor()
    out = enc.update(KEY_SIG) + enc.finalize()
    return bytes(a ^ b for a, b in zip(out, DATA_SIG))


cands = {}
r0 = sorted(PKG.glob("*.r"), key=lambda p: p.stat().st_size)[0]
head = r0.read_bytes()[:96]
cands["r_head[48:64]"] = head[48:64]
cands["r_head[48:64]_rev"] = bytes(reversed(head[48:64]))
cands["md5(r_head16)"] = hashlib.md5(head[48:64]).digest()
cands["sha256(r_head16)[:16]"] = hashlib.sha256(head[48:64]).digest()[:16]

for suffix in (".hash", ".bytes", ".version"):
    p = PKG / ("BuildinCatalog" + suffix)
    if not p.exists():
        continue
    b = p.read_bytes()
    cands["cat" + suffix + "[0:16]"] = b[:16]
    cands["md5(cat" + suffix + ")"] = hashlib.md5(b).digest()
    cands["sha256(cat" + suffix + ")[:16]"] = hashlib.sha256(b).digest()[:16]
    txt = b.strip()
    if len(txt) == 32:
        try:
            cands["cat" + suffix + "_hex32"] = bytes.fromhex(txt.decode())
        except ValueError:
            pass

# .res 根目录两个 json
for name in ("BuildinCatalog.json", "BuildinCatalog.bytes", "BuildinCatalog.hash"):
    p = PKG.parent / name
    if p.exists():
        b = p.read_bytes()
        cands["root_" + name + "[0:16]"] = b[:16]
        cands["md5(root_" + name + ")"] = hashlib.md5(b).digest()

print("candidates=%d" % len(cands))
hit = 0
for name, kb in cands.items():
    if not kb or len(kb) != 16:
        continue
    out = decrypt_key(kb)
    if out == TARGET:
        hit += 1
        print("HIT|%s|key=%s" % (name, kb.hex()))
print("hits=%d" % hit)
print("head16=", head[48:64].hex())
