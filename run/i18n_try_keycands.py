# -*- coding: utf-8 -*-
"""只读：用本工程可见的 16 字节值当候选 keybytes，验证 UnityCN 的 decrypt_key 是否等于 "UnityFS"。
算法（UnityPy）：AES-ECB(keybytes).encrypt(key_sig) XOR data_sig == b"UnityFS"。
命中即得到 bundle 解密 key（两服同 key_sig）。"""
import hashlib
import io
import pathlib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import UnityPy
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

KEY_SIG = b"q.M*Q6M+G#`}`^<4"
DATA_SIG = bytes.fromhex("6aea96ac429d18518fb23d4ff7ac3e4f")
TARGET = b"#$unity3dchina!@"

DATA = pathlib.Path(r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data")


def decrypt_key(keybytes):
    cipher = Cipher(algorithms.AES(keybytes), modes.ECB())
    enc = cipher.encryptor()
    out = enc.update(KEY_SIG) + enc.finalize()
    return bytes(a ^ b for a, b in zip(out, DATA_SIG))


def md5(b):
    return hashlib.md5(b).digest()


def sha256(b):
    return hashlib.sha256(b).digest()


cands = {}


def add(name, b):
    if b and len(b) >= 16:
        cands[name + "[0:16]"] = b[:16]
        cands[name + "[-16:]"] = b[-16:]
    if b:
        cands["md5(" + name + ")"] = md5(b)
        cands["sha256(" + name + ")[:16]"] = sha256(b)[:16]


# globalgamemanagers: PlayerSettings.productGUID / AID
ggm = UnityPy.load(io.BytesIO((DATA / "globalgamemanagers").read_bytes()))
for obj in ggm.objects:
    if obj.type.name != "PlayerSettings":
        continue
    d = obj.read()
    pg = getattr(d, "productGUID", None)
    if pg is not None:
        raw = bytes(
            [(getattr(pg, "data_%d_" % i) >> (8 * k)) & 0xFF for i in range(4) for k in range(4)]
        )
        add("productGUID", raw)
        add("productGUID_le", bytes(reversed(raw)))
    aid = getattr(d, "AID", None)
    if aid is not None:
        raw = bytes(getattr(aid, "bytes_%d_" % i) & 0xFF for i in range(16))
        add("AID", raw)
        add("AID_le", bytes(reversed(raw)))

# resources.assets: appConfig 的 launchSecret / platformAppSecret
env = UnityPy.load(io.BytesIO((DATA / "resources.assets").read_bytes()))
import json  # noqa: E402

for obj in env.objects:
    if obj.type.name != "TextAsset":
        continue
    d = obj.read()
    if d.m_Name == "appConfig":
        cfg = json.loads(d.m_Script)
        for k in ("launchSecret", "platformAppSecret", "secretId", "secretKey", "channel", "appVersion"):
            v = cfg.get(k)
            if isinstance(v, str) and v:
                add("appConfig." + k, v.encode())
        break

# 常见字符串候选
for s in ("0release", "static_package", "default_package", "AzurPromilia", "azurpromilia",
          "AzurPromiliaJP", "Yostar", "yostar", "manjuu", "AzurPromiliaJP_Data"):
    add("str(" + s + ")", s.encode())

print("candidates=%d" % len(cands))
hit = None
for name, kb in cands.items():
    if len(kb) != 16:
        continue
    try:
        out = decrypt_key(kb)
    except Exception:  # noqa: BLE001
        continue
    if out == TARGET:
        hit = (name, kb.hex())
        print("HIT|%s|key=%s" % (name, kb.hex()))
if not hit:
    print("NO_HIT|all_missed")
