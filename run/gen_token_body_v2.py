# -*- coding: utf-8 -*-
"""生成/复用 gate 的 X25519 密钥对 + rc4_key，并写 run/token_body.hex。

为什么需要：
  5014 SCEnterGameToken 字段 7 server_public_key 必须是真 X25519 公钥——
  客户端 GameEnterTokenHandle → DeriveKey 硬校验 version==3 且公钥 32 B，
  然后 X25519 GenerateSecret(客户端私钥, serverPub) → HKDF(SHA256) → 40 B material
  （c2s 20 B ‖ s2c 20 B，见 L3/azupro/D-静态反编译面.md §七）。
  占位 00..1f 能算出数但没有配对私钥，服务端无法复算 material（todo #54 必须真密钥对）。

输出：
  run/gate_x25519.json   {"private_hex","public_hex","rc4_hex","crytype","crypto_version","created"}
  run/token_body.hex     5014 体（字段 1/2/3/4/5/7；6 号在模型里不存在）

用法：
  py-run gen_token_body_v2.py                 # 复用已有密钥（没有才生成）
  py-run gen_token_body_v2.py --regen         # 强制重生成（客户端已绑旧钥时用；须重启游戏）
"""
import json
import os
import secrets
import sys
import time

from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat, PublicFormat

HERE = os.path.dirname(os.path.abspath(__file__))
KEYFILE = os.path.join(HERE, "gate_x25519.json")
OUT = os.path.join(HERE, "token_body.hex")

CRYTYPE = 1          # 占位：语义未证（0/1/2/3），上一轮 1 已到 ② 态（体合法）
CRYPTO_VERSION = 3   # GateEcdhHandshake.Version 实读


def pb_varint(v):
    out = bytearray()
    while True:
        b = v & 0x7F
        v >>= 7
        if v:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def lp(field_no, payload):
    """length-delimited 字段（string / bytes）。"""
    return bytes([(field_no << 3) | 2]) + pb_varint(len(payload)) + payload


def vi(field_no, value):
    """varint 字段（uint32）。"""
    return bytes([(field_no << 3) | 0]) + pb_varint(value)


def load_or_create(regen=False):
    if not regen and os.path.exists(KEYFILE):
        try:
            with open(KEYFILE, encoding="utf-8") as f:
                d = json.load(f)
            priv = bytes.fromhex(d["private_hex"])
            pub = bytes.fromhex(d["public_hex"])
            if len(priv) == 32 and len(pub) == 32:
                return d, "reuse"
        except Exception as e:
            print("KEYFILE unreadable, regenerating: %s" % e)
    priv = X25519PrivateKey.generate()
    priv_raw = priv.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption())
    pub_raw = priv.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    d = {
        "private_hex": priv_raw.hex(),
        "public_hex": pub_raw.hex(),
        "rc4_hex": secrets.token_hex(16),
        "crytype": CRYTYPE,
        "crypto_version": CRYPTO_VERSION,
        "created": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    with open(KEYFILE, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    return d, "generated"


def main():
    regen = "--regen" in sys.argv
    d, how = load_or_create(regen)
    pub = bytes.fromhex(d["public_hex"])
    rc4 = bytes.fromhex(d["rc4_hex"])
    body = b""
    body += lp(1, b"1")                          # server_param1
    body += lp(2, rc4)                           # rc4_key（16 B；X25519 路径下用途待证）
    body += lp(3, b"2")                          # server_param2
    body += vi(4, int(d.get("crytype", CRYTYPE)))  # crytype
    body += vi(5, int(d.get("crypto_version", CRYPTO_VERSION)))  # crypto_version = 3
    body += lp(7, pub)                           # server_public_key（32 B 真 X25519 公钥）
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(body.hex())
    # 只写位置与该露的指纹，不打印私钥
    print("key=%s pub_sha8=%s rc4_len=%d body_len=%d" % (
        how, __import__("hashlib").sha256(pub).hexdigest()[:8], len(rc4), len(body)))
    print("pub_hex=%s" % d["public_hex"])
    print("out=%s" % OUT)


if __name__ == "__main__":
    main()
