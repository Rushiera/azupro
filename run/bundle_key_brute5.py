# -*- coding: utf-8 -*-
"""可打印 ASCII 16 窗口（任意标点）暴力搜 UnityCN bundle key —— 正确判据。

与 brute3（\\w{16}）的差别：key 可能含 `. # $ * + < } 等非 \w 字符。
判据：AES-ECB(k).encrypt(key_sig) XOR data_sig == b"#$unity3dchina!@"

用法：py-run bundle_key_brute5.py <file> [...]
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


def check(kb):
    if len(kb) != 16:
        return False
    try:
        enc = Cipher(algorithms.AES(kb), modes.ECB()).encryptor().update(KEY_SIG)
    except Exception:
        return False
    return bytes(x ^ y for x, y in zip(DATA_SIG, enc)) == SIG


for path in sys.argv[1:]:
    t0 = time.time()
    data = open(path, "rb").read()
    cands = set()
    for m in re.finditer(rb"[\x20-\x7e]{16,}", data):
        s = m.group(0)
        for i in range(len(s) - 15):
            cands.add(s[i:i + 16])
    hits = [c for c in cands if check(c)]
    print("%s: %d B printable-cands=%d hits=%d %.1fs"
          % (path.split("\\")[-1], len(data), len(cands), len(hits), time.time() - t0), flush=True)
    for h in hits:
        print("  HIT %r hex=%s" % (h, h.hex()), flush=True)
    if hits:
        with open(r"D:\Mau\WorkSpace\azupro\raw\azupro\run\bundle_key.txt", "w", encoding="utf-8") as f:
            f.write(hits[0].hex() + "\n")
        print("written run/bundle_key.txt", flush=True)
