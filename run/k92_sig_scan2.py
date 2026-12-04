# -*- coding: utf-8 -*-
"""k92：UnityCN 签名穷举（多派生 × 双向 × 全窗口）——判 key 是否适用于 PGR 式结构。

用法：python k92_sig_scan2.py <bundle> <key>
候选派生：直接 16B / SHA256[:16] / SHA256[16:32] / MD5
候选方向：AES-ECB encrypt / decrypt
判据：AES(kb, W1)[dir] XOR W2 == b"#$unity3dchina!@"，W1/W2 覆盖 0x00..0x200 全 16 字节窗口。
"""
import hashlib
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from Crypto.Cipher import AES

SIG = b"#$unity3dchina!@"

path = sys.argv[1]
key = sys.argv[2]
raw = key.encode("utf-8")
h = hashlib.sha256(raw).digest()

variants = {
    "direct16": raw,
    "sha256-0-16": h[:16],
    "sha256-16-32": h[16:32],
    "md5": hashlib.md5(raw).digest(),
}

with open(path, "rb") as fh:
    buf = fh.read(0x400)

windows = {i: buf[i:i + 16] for i in range(0, 0x200)}
hits = 0
for vname, kb in variants.items():
    if len(kb) != 16:
        continue
    for dname in ("encrypt", "decrypt"):
        table = {}
        for i, w in windows.items():
            c = AES.new(kb, AES.MODE_ECB)
            table[i] = c.encrypt(w) if dname == "encrypt" else c.decrypt(w)
        for i, out in table.items():
            target = bytes(a ^ b for a, b in zip(out, SIG))
            for j, w in windows.items():
                if w == target and i != j:
                    hits += 1
                    print("HIT %-12s %-8s key_sig@0x%03x data_sig@0x%03x" % (vname, dname, i, j))
print("hits =", hits)
