# -*- coding: utf-8 -*-
"""按 UnityPy 真实算法（AES-ECB 加密 key_sig 后 XOR data_sig）暴力搜 bundle key。

decrypt_key(key_sig, data_sig, keybytes):
    enc = AES-ECB(keybytes).encrypt(key_sig)
    return data_sig XOR enc      # 期望 == b"UnityFS\\0"
"""
import re
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

KEY_SIG = b"q.M*Q6M+G#`}`^<4"
DATA_SIG = b"j\xea\x96\xacB\x9d\x18Q\x8f\xb2=O\xf7\xac>O"
META = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\il2cpp_data\Metadata\global-metadata.dat"

def check(keybytes: bytes) -> bool:
    if len(keybytes) != 16:
        return False
    try:
        enc = Cipher(algorithms.AES(keybytes), modes.ECB()).encryptor().update(KEY_SIG)
    except Exception:
        return False
    out = bytes(x ^ y for x, y in zip(DATA_SIG, enc[:len(DATA_SIG)]))
    return out[:7] == b"UnityFS"

def main():
    data = open(META, "rb").read()
    print("metadata:", len(data), "head:", data[:12].hex())
    cands = list(dict.fromkeys(re.findall(rb"(?=(\w{16}))", data)))
    print("ascii-word candidates:", len(cands))
    hits = [k for k in cands if check(k)]
    print("hits:", hits)
    # 再加一轮：非 ASCII 全滑窗（16B 步长 1）—— 55M 次太慢，先跑 1/16 抽样
    if not hits:
        print("no ascii hit; sampling raw windows (stride 16)...")
        n = 0
        for off in range(0, len(data) - 16, 16):
            if check(data[off:off + 16]):
                hits.append(data[off:off + 16])
                print("hit at", off)
                break
            n += 1
        print("sampled", n)
    if hits:
        with open(r"D:\Mau\WorkSpace\azupro\raw\azupro\run\bundle_key.txt", "w", encoding="utf-8") as f:
            for k in hits:
                f.write(k.hex() + "\n")
        print("written:", hits)
    else:
        print("NOT FOUND")

main()
