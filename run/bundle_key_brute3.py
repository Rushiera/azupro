# -*- coding: utf-8 -*-
"""正确判据暴力搜 UnityCN bundle key。

上工-12 的判据是 out[:7] == b"UnityFS"（错）。
UnityPy 真判据（helpers/ArchiveStorageManager.py:12）：
    UNITY3D_SIGNATURE = b"#$unity3dchina!@"
    decrypt_key(key_sig, data_sig, keybytes) = AES-ECB(keybytes).encrypt(key_sig) XOR data_sig
    → 结果必须 16 字节全等 UNITY3D_SIGNATURE

用法：py-run bundle_key_brute3.py [文件键 ...]
"""
import re
import sys
import time

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

KEY_SIG = b"q.M*Q6M+G#`}`^<4"
DATA_SIG = b"j\xea\x96\xacB\x9d\x18Q\x8f\xb2=O\xf7\xac>O"
SIG = b"#$unity3dchina!@"

GAME = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP"

FILES = {
    "metadata_raw": GAME + r"\AzurPromiliaJP_Data\il2cpp_data\Metadata\global-metadata.dat",
    "metadata_dec": r"D:\Mau\WorkSpace\azupro\raw\azupro\raw\external\global-metadata.decrypted.dat",
    "GameAssembly": GAME + r"\GameAssembly.dll",
    "UnityPlayer": GAME + r"\UnityPlayer.dll",
    "exe": GAME + r"\AzurPromiliaJP.exe",
    "Base": GAME + r"\AzurPromiliaJPBase.dll",
}


def check(kb):
    if len(kb) != 16:
        return False
    try:
        enc = Cipher(algorithms.AES(kb), modes.ECB()).encryptor().update(KEY_SIG)
    except Exception:
        return False
    return bytes(x ^ y for x, y in zip(DATA_SIG, enc)) == SIG


def cands_word(data):
    return list(dict.fromkeys(re.findall(rb"(?=(\w{16}))", data)))


def main():
    keys = sys.argv[1:] or list(FILES.keys())
    any_hit = False
    for name in keys:
        path = FILES[name]
        t0 = time.time()
        data = open(path, "rb").read()
        cands = cands_word(data)
        t1 = time.time()
        hits = [k for k in cands if check(k)]
        print(
            "%s: %d B cands=%d hits=%d (read+regex %.1fs, check %.1fs)"
            % (name, len(data), len(cands), len(hits), t1 - t0, time.time() - t1),
            flush=True,
        )
        for h in hits:
            print("  HIT %r hex=%s" % (h, h.hex()), flush=True)
        if hits:
            any_hit = True
            with open(r"D:\Mau\WorkSpace\azupro\raw\azupro\run\bundle_key.txt", "w", encoding="utf-8") as f:
                f.write(hits[0].hex() + "\n")
    print("RESULT:", "FOUND" if any_hit else "NOT FOUND", flush=True)


main()
