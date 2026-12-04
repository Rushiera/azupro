# -*- coding: utf-8 -*-
"""k91：UnityCN 签名穷举定位（找 key_sig / data_sig 在文件头里的真实偏移）。

用法：python k91_sig_scan.py <bundle> <key>
原理：需要 W2 == AES-ECB(key16, W1) XOR b"#$unity3dchina!@"；
对 0x00..0x200 所有 16 字节窗口 W1/W2 交叉比对，命中即报偏移。
"""
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from Crypto.Cipher import AES

SIG = b"#$unity3dchina!@"

path = sys.argv[1]
key = sys.argv[2]

with open(path, "rb") as fh:
    buf = fh.read(0x400)

kb = key.encode("utf-8")
print("key len =", len(kb), repr(key))

windows = {i: buf[i:i + 16] for i in range(0, 0x200)}
enc = {}
for i, w in windows.items():
    enc[i] = AES.new(kb, AES.MODE_ECB).encrypt(w)

hits = 0
for i, e in enc.items():
    target = bytes(a ^ b for a, b in zip(e, SIG))  # 期望的 data_sig 值
    for j, w in windows.items():
        if w == target:
            hits += 1
            print("HIT key_sig@0x%03x  data_sig@0x%03x" % (i, j))
print("hits =", hits)
