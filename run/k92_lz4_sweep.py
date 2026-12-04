# -*- coding: utf-8 -*-
"""k92：全起点扫 LZ4（找 blocksInfo 密文/明文真实起点）。

用法：python k92_lz4_sweep.py <bundle>
判据：某起点处 lz4 block 解出 uncompressedBlocksInfoSize 字节，且首 4 字节 BE = blockCount(1..65536)，
      且 blockCount*16+4 处是 nodeCount(1..1M)。
"""
import struct
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import lz4.block


def parse_header(buf):
    pos = 0
    (version,) = struct.unpack_from(">I", buf, 8)
    pos = 12

    def cstr(p):
        end = buf.index(b"\x00", p)
        return buf[p:end].decode("latin1"), end + 1

    uv, pos = cstr(pos)
    ur, pos = cstr(pos)
    (size,) = struct.unpack_from(">q", buf, pos)
    pos += 8
    (bc,) = struct.unpack_from(">I", buf, pos)
    pos += 4
    (bu,) = struct.unpack_from(">I", buf, pos)
    pos += 4
    (flags,) = struct.unpack_from(">I", buf, pos)
    pos += 4
    return {"version": version, "size": size, "cs": bc, "us": bu, "flags": flags, "pos": pos}


def ok_structure(plain):
    if len(plain) < 8:
        return None
    (bc,) = struct.unpack_from(">i", plain, 0)
    if not (0 < bc <= 65536):
        return None
    off = 4 + bc * 16
    if off + 4 > len(plain):
        return None
    (nc,) = struct.unpack_from(">i", plain, off)
    if not (0 < nc <= 1 << 20):
        return None
    return bc, nc, off + 4


path = sys.argv[1]
with open(path, "rb") as fh:
    data = fh.read()

h = parse_header(data)
cs, us = h["cs"], h["us"]
print("header =", h)
print("sweep 0x00..0x140 for lz4 blocksInfo (cs=%d us=%d)" % (cs, us))

found = 0
for st in range(0, 0x140):
    blob = data[st:st + cs]
    if len(blob) < cs:
        break
    try:
        plain = lz4.block.decompress(blob, uncompressed_size=us)
    except Exception:  # noqa: BLE001
        continue
    if len(plain) != us:
        continue
    r = ok_structure(plain)
    print("  start=0x%03x  LZ4 OK  head=%s  struct=%s" % (st, plain[:24].hex(), r))
    found += 1

print("lz4 hits =", found)

# 另试：明文未压缩（cs==us 或直接读 us 字节）
for st in (h["pos"], 0x80, 0x30):
    plain = data[st:st + us]
    r = ok_structure(plain)
    if r:
        print("  start=0x%03x  RAW structure=%s" % (st, r))
