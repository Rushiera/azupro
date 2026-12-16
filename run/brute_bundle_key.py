# -*- coding: utf-8 -*-
"""复刻 UnityPy.decrypt_key（用 cryptography 取代 pycryptodome），对 global-metadata.dat 暴力搜 bundle key。

判据：
  - 打印 UnityPy.decrypt_key 源码（确认算法）
  - 用 cryptography 复刻后对 metadata 里的 \w{16} 候选逐个试
  - 命中 → key 打印 + 落盘 workspace:azupro/raw/azupro/run/bundle_key.txt
"""
import re, inspect
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from UnityPy.helpers import ArchiveStorageManager as A
print("---- decrypt_key src ----")
print(inspect.getsource(A.decrypt_key))

SIG16 = b"UnityFS\x00"[:8]  # UnityPy 里 UNITY3D_SIGNATURE 应该是 b"UnityFS\x00"

def aes_cbc_decrypt(key: bytes, iv: bytes, data: bytes) -> bytes:
    c = Cipher(algorithms.AES(key), modes.CBC(iv))
    d = c.decryptor()
    return d.update(data) + d.finalize()

def variant1(key_sig, data_sig, key):
    # 最常见形态：AES-128-CBC, key=key, iv=data_sig 前16
    return aes_cbc_decrypt(key, data_sig[:16], key_sig)[:8]

def variant2(key_sig, data_sig, key):
    return aes_cbc_decrypt(key, data_sig[16:32], key_sig)[:8]

def variant3(key_sig, data_sig, key):
    # ECB
    c = Cipher(algorithms.AES(key), modes.ECB())
    d = c.decryptor()
    return (d.update(key_sig) + d.finalize())[:8]

META = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\il2cpp_data\Metadata\global-metadata.dat"
data = open(META, "rb").read()
print("metadata bytes:", len(data), "head:", data[:16].hex())

cands = re.findall(rb"(?=(\w{16}))", data)
print("candidates:", len(cands))
uniq = list(dict.fromkeys(cands))
print("unique:", len(uniq))

SIGS = [b"UnityFS\x00", b"UnityFS\0\0"]
found = []
tested = 0
for k in uniq:
    tested += 1
    for vn, fn in (("cbc_iv0", variant1), ("cbc_iv1", variant2), ("ecb", variant3)):
        try:
            out = fn(b"q.M*Q6M+G#`}`^<4", b"j\xea\x96\xacB\x9d\x18Q\x8f\xb2=O\xf7\xac>O", k)
        except Exception:
            continue
        if out[:7] == b"UnityFS":
            found.append((k, vn, out))
            print("FOUND", k, vn, out)
print(f"tested keys={tested} found={len(found)}")
if found:
    with open(r"D:\Mau\WorkSpace\azupro\raw\azupro\run\bundle_key.txt", "w", encoding="utf-8") as f:
        for k, vn, out in found:
            f.write(f"{k.decode('latin1')}\t{vn}\t{out.hex()}\n")
    print("written bundle_key.txt")
