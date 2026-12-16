# -*- coding: utf-8 -*-
"""全字节滑窗（步长 1）暴力搜 UnityCN bundle key —— 正确判据。

上工-12 用 \w{16} 只覆盖「字母数字下划线」，且判据写成 b"UnityFS"（错）。
本脚本覆盖任意 16 字节窗口，判据 = b"#$unity3dchina!@"。

用法：py-run bundle_key_brute4.py <file> [start_hex] [end_hex] [stride]
判据输出：第一处命中即打印并写 run/bundle_key.txt。
成本：31.9 MB UnityPlayer ≈ 3200 万窗口/AES；允许分段（start/end）以适配 120 s。
"""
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


def enc16(kb):
    return Cipher(algorithms.AES(kb), modes.ECB()).encryptor().update(KEY_SIG)


def main():
    path = sys.argv[1]
    start = int(sys.argv[2], 16) if len(sys.argv) > 2 else 0
    end = int(sys.argv[3], 16) if len(sys.argv) > 3 else None
    stride = int(sys.argv[4]) if len(sys.argv) > 4 else 1
    data = open(path, "rb").read()
    end = len(data) - 16 if end is None or end <= 0 else min(end, len(data) - 16)
    t0 = time.time()
    n = 0
    hit = None
    for off in range(start, end, stride):
        kb = data[off:off + 16]
        try:
            enc = enc16(kb)
        except Exception:
            continue
        if bytes(x ^ y for x, y in zip(DATA_SIG, enc)) == SIG:
            hit = (off, kb)
            break
        n += 1
        if n % 2000000 == 0:
            print("  ... %d windows, %.1fs, off=%#x" % (n, time.time() - t0, off), flush=True)
    print("file=%s range=%#x..%#x stride=%d windows=%d %.1fs"
          % (path, start, end, stride, n, time.time() - t0), flush=True)
    if hit:
        print("HIT off=%#x key=%r hex=%s" % (hit[0], hit[1], hit[1].hex()), flush=True)
        with open(r"D:\Mau\WorkSpace\azupro\raw\azupro\run\bundle_key.txt", "w", encoding="utf-8") as f:
            f.write(hit[1].hex() + "\n")
    else:
        print("NOT FOUND in this range", flush=True)


main()
