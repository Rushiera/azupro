# -*- coding: utf-8 -*-
"""对给定候选做 UnityCN key 验证（正确判据）。

用法：py-run check_keys.py text:xxx hex:yyy ...
"""
import sys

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
        return None
    enc = Cipher(algorithms.AES(kb), modes.ECB()).encryptor().update(KEY_SIG)
    return bytes(x ^ y for x, y in zip(DATA_SIG, enc))


for a in sys.argv[1:]:
    if a.startswith("hex:"):
        kb = bytes.fromhex(a[4:])
    else:
        kb = a[5:].encode("utf-8", "surrogateescape") if a.startswith("text:") else a.encode()
    out = check(kb)
    print("%-40r len=%d -> %r  %s" % (kb, len(kb), out, "HIT" if out == SIG else ""))
