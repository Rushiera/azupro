# -*- coding: utf-8 -*-
"""k92：block data 解密候选穷举（判据 = LZ4 解出 usize）。

用法：python k92_block_brute.py <bundle> <key> [nblocks]
候选：identity / ^0x40 / ^0xFF / AES-CTR(k1) / AES-CTR(k2) 各 two nonce 变体 / 计数器 = 块号或 0
"""
import hashlib
import struct
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import lz4.block
from Crypto.Cipher import AES


def parse_header(buf):
    (version,) = struct.unpack_from(">I", buf, 8)
    pos = 12

    def cstr(p):
        end = buf.index(b"\x00", p)
        return buf[p:end].decode("latin1"), end + 1

    uv, pos = cstr(pos)
    ur, pos = cstr(pos)
    (size,) = struct.unpack_from(">q", buf, pos)
    pos += 8
    (cs,) = struct.unpack_from(">I", buf, pos)
    pos += 4
    (us,) = struct.unpack_from(">I", buf, pos)
    pos += 4
    (flags,) = struct.unpack_from(">I", buf, pos)
    pos += 4
    return {"cs": cs, "us": us, "flags": flags, "pos": pos}


path = sys.argv[1]
key = sys.argv[2]
nblocks = int(sys.argv[3]) if len(sys.argv) > 3 else 3

raw = key.encode("utf-8")
sha = hashlib.sha256(raw).digest()

with open(path, "rb") as fh:
    data = fh.read()

h = parse_header(data)
bi_start = None
for st in range(h["pos"], 0x200):
    try:
        bi = lz4.block.decompress(data[st:st + h["cs"]], uncompressed_size=h["us"])
    except Exception:  # noqa: BLE001
        continue
    bi_start = st
    break
(bc,) = struct.unpack_from(">i", bi, 0x10)
blocks = [struct.unpack_from(">IIH", bi, 0x14 + i * 10) for i in range(bc)]
pos0 = bi_start + h["cs"]

cands = {
    "identity": lambda b, i, u: b,
    "xor40": lambda b, i, u: bytes(c ^ 0x40 for c in b),
    "xorFF": lambda b, i, u: bytes(c ^ 0xFF for c in b),
}

for kn, kb in (("pw16", raw[:16]), ("sha0", sha[:16]), ("sha16", sha[16:32])):
    if len(kb) != 16:
        continue
    for nn, nonce in (("n0", b"\x00" * 16),):
        for cn, civ in (("c0", 0), ("ci", None)):
            name = "ctr-%s-%s-%s" % (kn, nn, cn)

            def make(kb=kb, nonce=nonce, civ=civ):
                def f(b, i, u):
                    iv = civ if civ is not None else i * 4
                    return AES.new(kb, AES.MODE_CTR, nonce=nonce, initial_value=iv).decrypt(b)
                return f
            cands[name] = make()

print("blocks:", blocks[:nblocks], "dataStart=0x%x" % pos0)
for name, f in cands.items():
    pos = pos0
    ok = 0
    detail = []
    for i, (u, c, fl) in enumerate(blocks[:nblocks]):
        blob = data[pos:pos + c]
        pos += c
        try:
            dec = f(blob, i, u)
            p = lz4.block.decompress(dec, uncompressed_size=u)
            if len(p) == u:
                ok += 1
                detail.append("b%d OK" % i)
            else:
                detail.append("b%d len%d" % (i, len(p)))
        except Exception as exc:  # noqa: BLE001
            detail.append("b%d %s" % (i, str(exc)[:24]))
    print("  %-22s ok=%d/%d  %s" % (name, ok, nblocks, "; ".join(detail)))
