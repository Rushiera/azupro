# -*- coding: utf-8 -*-
"""k92：按 PGR/UnityPy 的 ArchiveStorage 变换试解 block data（不校验签名）。

用法：python k92_unitycn_try.py <bundle> <key>
变换（UnityPy helpers/ArchiveStorageManager.py L67-143）：
  vec(data,key) @0x30/0x40 -> data' = AES-ECB(key16, key_vec) XOR data_vec -> nibble 展开
  index = data'[:16] · substitute = 4x4 转置(data'[16:32])
  逐块 decrypt_block(block_cipher, block_index) -> LZ4 解压
判据：解出 131072 字节（block usize）。
"""
import struct
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import lz4.block
from Crypto.Cipher import AES

UNITY3D_SIGNATURE = b"#$unity3dchina!@"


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
    return {"version": version, "size": size, "cs": cs, "us": us, "flags": flags, "pos": pos}


class Deco:
    def __init__(self, data_vec, key_vec, kb, start):
        enc = AES.new(kb, AES.MODE_ECB).encrypt(key_vec)
        raw = bytes(a ^ b for a, b in zip(data_vec, enc))
        nib = bytes(n for byte in raw for n in (byte >> 4, byte & 0xF))
        self.index = nib[:0x10]
        self.substitute = bytes(nib[0x10 + i * 4 + j] for j in range(4) for i in range(4))
        self.start = start

    def decrypt_byte(self, view, offset, index):
        b = (self.substitute[((index >> 2) & 3) + 4]
             + self.substitute[index & 3]
             + self.substitute[((index >> 4) & 3) + 8]
             + self.substitute[(index % 256 >> 6) + 12])
        view[offset] = ((self.index[view[offset] & 0xF] - b) & 0xF
                        | 0x10 * (self.index[view[offset] >> 4] - b)) % 256
        return view[offset], offset + 1, index + 1

    def decrypt(self, data, index, remaining):
        view = memoryview(data)
        offset = 0
        cur, offset, index = self.decrypt_byte(view, offset, index)
        hi, lo = cur >> 4, cur & 0xF
        if hi == 0xF:
            b = 0xFF
            while b == 0xFF:
                b, offset, index = self.decrypt_byte(view, offset, index)
                hi += b
        offset += hi
        if offset < remaining:
            _, offset, index = self.decrypt_byte(view, offset, index)
            _, offset, index = self.decrypt_byte(view, offset, index)
            if lo == 0xF:
                b = 0xFF
                while b == 0xFF:
                    b, offset, index = self.decrypt_byte(view, offset, index)
        return offset

    def decrypt_block(self, blob, index):
        data = bytearray(blob)
        offset = 0
        size = len(data)
        while offset < size:
            offset += self.decrypt(memoryview(data)[offset:], index, size - offset)
            index += 1
        return bytes(data)


path = sys.argv[1]
key = sys.argv[2]
kb = key.encode("utf-8")[:16]

with open(path, "rb") as fh:
    data = fh.read()

h = parse_header(data)
print("header:", h)

# blocksInfo 起点
bi_start = None
for st in range(h["pos"], 0x200):
    try:
        bi = lz4.block.decompress(data[st:st + h["cs"]], uncompressed_size=h["us"])
    except Exception:  # noqa: BLE001
        continue
    bi_start = st
    break
(block_count,) = struct.unpack_from(">i", bi, 0x10)
blocks = [struct.unpack_from(">IIH", bi, 0x14 + i * 10) for i in range(block_count)]
data_start = bi_start + h["cs"]
print("blocksInfo@0x%x dataStart@0x%x blocks=%d" % (bi_start, data_start, block_count))

# 4 个向量：0x2C 起 unknown + data/key + data_sig/key_sig
for start in (0x2C, 0x2C + 4):
    data_vec = data[start + 4:start + 20]
    key_vec = data[start + 20:start + 36]
    data_sig = data[start + 36:start + 52]
    key_sig = data[start + 52:start + 68]
    sig = bytes(a ^ b for a, b in zip(data_sig, AES.new(kb, AES.MODE_ECB).encrypt(key_sig)))
    print("\nstart=0x%x sig=%r (want %r) %s"
          % (start, sig, UNITY3D_SIGNATURE, "MATCH" if sig == UNITY3D_SIGNATURE else ""))
    deco = Deco(data_vec, key_vec, kb, start)
    print("  index=%s substitute=%s" % (deco.index.hex(), deco.substitute.hex()))
    pos = data_start
    ok = 0
    for i, (u, c, f) in enumerate(blocks[:4]):
        blob = data[pos:pos + c]
        pos += c
        dec = deco.decrypt_block(blob, i)
        try:
            p = lz4.block.decompress(dec, uncompressed_size=u)
            print("  block %d: LZ4 OK %d bytes  head=%s" % (i, len(p), p[:16].hex()))
            ok += 1
        except Exception as exc:  # noqa: BLE001
            print("  block %d: LZ4 FAIL %s  dec_head=%s" % (i, str(exc)[:50], dec[:16].hex()))
    print("  ok=%d/4" % ok)
