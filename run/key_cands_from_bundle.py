# -*- coding: utf-8 -*-
"""用**正确判据**测试「bundle 自身 blocksInfo 头部派生」的 16 字节候选是否为 key。

背景：上工-12 用错误判据（b"UnityFS"）测过 48edbeaa… 等 7 个候选，结论不可用。
本轮判据修正为 b"#$unity3dchina!@"，故重测 —— 候选 = blocksInfo 前 256 字节的**所有 16 窗口**。

用法：py-run key_cands_from_bundle.py <file.r> [...]
"""
import struct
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
    try:
        enc = Cipher(algorithms.AES(kb), modes.ECB()).encryptor().update(KEY_SIG)
    except Exception:
        return False
    return bytes(x ^ y for x, y in zip(DATA_SIG, enc)) == SIG


for path in sys.argv[1:]:
    b = open(path, "rb").read(4096)
    # 头解析：找 blocksInfo 起点（与 r_header2 同逻辑）
    p = b.index(b"\0") + 1          # "UnityFS"
    ver = struct.unpack_from(">I", b, p)[0]
    p += 4
    p = b.index(b"\0", p) + 1
    p = b.index(b"\0", p) + 1
    p += 8 + 4 + 4 + 4              # size/i64 + cbis + ubis + flags
    if ver >= 7:
        p = (p + 15) // 16 * 16
    base = p
    print("%s blocksInfo@%#x ver=%d" % (path.split("\\")[-1], base, ver), flush=True)
    hits = []
    for i in range(0, 240):
        kb = b[base + i:base + i + 16]
        if len(kb) < 16:
            break
        if check(kb):
            hits.append((i, kb))
            print("  HIT off=+%d %r hex=%s" % (i, kb, kb.hex()), flush=True)
    if not hits:
        print("  no hit in 240 windows", flush=True)
    # 顺带：把前 4 个结构候选单独打出来（便于人工核对）
    for name, off in (("unknown+data", 0), ("data", 4), ("key", 20), ("dsig", 37), ("ksig", 53)):
        kb = b[base + off:base + off + 16]
        print("  cand %-12s @+%d %s check=%s" % (name, off, kb.hex(), check(kb)), flush=True)
