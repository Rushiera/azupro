# -*- coding: utf-8 -*-
"""k92：block data 密码模式穷举（判据 = LZ4 解出 usize）。

用法：python k92_cipher_brute.py <bundle> <key>
key 派生：pw16 / sha256[:16] / sha256[16:32] / md5
模式：CTR(iv=0 / iv=块号) · CFB · OFB · CBC(iv=0)
"""
import hashlib
import struct
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import lz4.block
from Crypto.Cipher import AES


def parse_header(buf):
    pos = 12

    def cstr(p):
        end = buf.index(b"\x00", p)
        return buf[p:end].decode("latin1"), end + 1

    uv, pos = cstr(pos)
    ur, pos = cstr(pos)
    pos += 8
    (cs,) = struct.unpack_from(">I", buf, pos)
    pos += 4
    (us,) = struct.unpack_from(">I", buf, pos)
    pos += 4
    pos += 4
    return {"cs": cs, "us": us, "pos": pos}


path = sys.argv[1]
key = sys.argv[2]
raw = key.encode("utf-8")
sha = hashlib.sha256(raw).digest()

with open(path, "rb") as fh:
    data = fh.read(0x20000)

h = parse_header(data)
bi_start = None
for st in [0x80] + list(range(h["pos"], 0x100)):
    try:
        bi = lz4.block.decompress(data[st:st + h["cs"]], uncompressed_size=h["us"])
    except Exception:  # noqa: BLE001
        continue
    bi_start = st
    break
(bc,) = struct.unpack_from(">i", bi, 0x10)
blocks = [struct.unpack_from(">IIH", bi, 0x14 + i * 10) for i in range(bc)]
pos0 = bi_start + h["cs"]

keys = [("pw16", raw[:16]), ("sha0", sha[:16]), ("sha16", sha[16:32]),
        ("md5", hashlib.md5(raw).digest())]
keys = [(n, k) for n, k in keys if len(k) == 16]

targets = []
pos = pos0
for i, (u, c, f) in enumerate(blocks[:2]):
    targets.append((i, u, data[pos:pos + c]))
    pos += c
print("blocksInfo@0x%x blocks=%d first two csize=%s" % (bi_start, bc, [(t[1], len(t[2])) for t in targets]))

found = 0
for kn, kb in keys:
    for mode in ("ctr0", "ctri", "cfb0", "ofb0", "cbc0"):
        for i, u, blob in targets:
            if mode == "ctr0":
                dec = AES.new(kb, AES.MODE_CTR, nonce=b"", initial_value=0).decrypt(blob)
            elif mode == "ctri":
                dec = AES.new(kb, AES.MODE_CTR, nonce=b"", initial_value=i).decrypt(blob)
            elif mode == "cfb0":
                dec = AES.new(kb, AES.MODE_CFB, iv=b"\x00" * 16, segment_size=128).decrypt(blob)
            elif mode == "ofb0":
                dec = AES.new(kb, AES.MODE_OFB, iv=b"\x00" * 16).decrypt(blob)
            else:
                dec = AES.new(kb, AES.MODE_CBC, iv=b"\x00" * 16).decrypt(blob[:len(blob) // 16 * 16])
            try:
                p = lz4.block.decompress(dec, uncompressed_size=u)
            except Exception:  # noqa: BLE001
                continue
            if len(p) == u:
                found += 1
                print("  HIT %-6s %-5s block %d -> LZ4 OK %d head=%s" % (kn, mode, i, len(p), p[:16].hex()))
print("hits =", found)
