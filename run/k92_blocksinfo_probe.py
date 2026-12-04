# -*- coding: utf-8 -*-
"""k92：定位 .r 的 blocksInfo 起点并试 LZ4 解压（判「是否真加密」）。

用法：python k92_blocksinfo_probe.py <bundle>
判据：解出 uncompressedBlocksInfoSize（853）字节且首 4 字节 BE = blockCount（1..4096），
      blockCount*16 + 4 + nodeCount + nodes 能正好铺满 853。
"""
import struct
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import lz4.block


def parse_header(buf):
    pos = 0
    sig = buf[0:8]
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
    return {"sig": sig, "version": version, "uv": uv, "ur": ur, "size": size,
            "blocks_info_csize": bc, "blocks_info_usize": bu, "flags": flags, "pos": pos}


def try_parse_blocksinfo(plain):
    """返回 (blockCount, nodeCount, consumed, ok) 或 None。"""
    if len(plain) < 8:
        return None
    (block_count,) = struct.unpack_from(">i", plain, 0)
    if not (0 < block_count <= 65536):
        return None
    off = 4
    blocks_size = block_count * 16
    if off + blocks_size + 4 > len(plain):
        return None
    off += blocks_size
    (node_count,) = struct.unpack_from(">i", plain, off)
    if not (0 < node_count <= 1 << 20):
        return None
    return block_count, node_count, off + 4


path = sys.argv[1]
with open(path, "rb") as fh:
    data = fh.read()
h = parse_header(data)
print("header =", {k: (v.decode('latin1') if isinstance(v, bytes) else v) for k, v in h.items()})
cs, us = h["blocks_info_csize"], h["blocks_info_usize"]
print("blocksInfo csize=%d usize=%d" % (cs, us))

starts = {
    "pos": h["pos"],
    "pos+4": h["pos"] + 4,
    "pos+0x40": h["pos"] + 0x40,
    "pos+0x44": h["pos"] + 0x44,
    "pos+0x45": h["pos"] + 0x45,
    "0x70": 0x70,
    "0x71": 0x71,
}

for name, st in sorted(starts.items(), key=lambda kv: kv[1]):
    blob = data[st:st + cs]
    if len(blob) < cs:
        print("  %-10s start=0x%02x  too short" % (name, st))
        continue
    print("  %-10s start=0x%02x  head=%s" % (name, st, blob[:16].hex()))
    for label, func in (
        ("lz4block", lambda b: lz4.block.decompress(b, uncompressed_size=us)),
        ("lz4frame", lambda b: lz4.frame.decompress(b)),
    ):
        try:
            plain = func(blob)
        except Exception as exc:  # noqa: BLE001
            print("      %-8s FAIL %s" % (label, str(exc)[:60]))
            continue
        if len(plain) != us:
            print("      %-8s len=%d (want %d)" % (label, len(plain), us))
            continue
        r = try_parse_blocksinfo(plain)
        print("      %-8s OK len=%d head=%s  parse=%s" % (label, len(plain), plain[:24].hex(), r))
