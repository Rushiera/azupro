# -*- coding: utf-8 -*-
"""在明文 PE（GameAssembly.dll / UnityPlayer.dll / exe / Base.dll）里搜 bundle 解密 key。

算法（UnityPy decrypt_key）：
    enc = AES-ECB(keybytes).encrypt(KEY_SIG); out = DATA_SIG XOR enc
    命中条件：out[:7] == b"UnityFS"
候选来源：ASCII `\\w{16}` 全扫（去重）
"""
import re, os, sys
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

KEY_SIG = b"q.M*Q6M+G#`}`^<4"
DATA_SIG = b"j\xea\x96\xacB\x9d\x18Q\x8f\xb2=O\xf7\xac>O"
ROOT = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP"
TARGETS = ["GameAssembly.dll", "AzurPromiliaJP.exe", "AzurPromiliaJPBase.dll", "UnityPlayer.dll"]

def check(keybytes: bytes) -> bool:
    if len(keybytes) != 16:
        return False
    try:
        enc = Cipher(algorithms.AES(keybytes), modes.ECB()).encryptor().update(KEY_SIG)
    except Exception:
        return False
    out = bytes(x ^ y for x, y in zip(DATA_SIG, enc))
    return out[:7] == b"UnityFS"

def main():
    found = []
    for t in TARGETS:
        p = os.path.join(ROOT, t)
        if not os.path.isfile(p):
            print("skip missing", t)
            continue
        data = open(p, "rb").read()
        cands = list(dict.fromkeys(re.findall(rb"(?=(\w{16}))", data)))
        print(f"{t}: {len(data)/1e6:.1f} MB candidates={len(cands)}")
        for i, k in enumerate(cands):
            if check(k):
                print("  HIT", k)
                found.append((t, k))
        del data
    if found:
        with open(r"D:\Mau\WorkSpace\azupro\raw\azupro\run\bundle_key.txt", "w", encoding="utf-8") as f:
            for t, k in found:
                f.write(f"{k.hex()}\t{k.decode('latin1')}\t{t}\n")
        print("written bundle_key.txt")
    else:
        print("NOT FOUND in PE ascii candidates")

main()
