# -*- coding: utf-8 -*-
"""对一个 .r 的 blocksInfo 试多种解压/变换组合，判「到底是不是真加密」。

组合：raw-LZ4 / XOR0x40+LZ4 / skip4+LZ4 / LZMA / zlib / XOR0x40 后看头
用法：py-run r_decompress_try.py <file.r>
"""
import lzma
import struct
import sys
import zlib

import lz4.block

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def header(b):
    p = b.index(b"\0") + 1
    ver = struct.unpack_from(">I", b, p)[0]
    p += 4
    p = b.index(b"\0", p) + 1
    p = b.index(b"\0", p) + 1
    size = struct.unpack_from(">q", b, p)[0]
    p += 8
    cbis, ubis, flags = struct.unpack_from(">III", b, p)
    p += 12
    if ver >= 7:
        p = (p + 15) // 16 * 16
    return dict(ver=ver, size=size, cbis=cbis, ubis=ubis, flags=flags, base=p)


def try_all(label, data, ubis):
    for name, fn in (
        ("lz4", lambda d: lz4.block.decompress(d, uncompressed_size=ubis)),
        ("lzma", lambda d: lzma.decompress(d)),
        ("zlib", lambda d: zlib.decompress(d)),
    ):
        try:
            out = fn(data)
            print("  %-6s %-10s OK len=%d head=%s" % (label, name, len(out), out[:24].hex()), flush=True)
            return out
        except Exception as e:
            print("  %-6s %-10s fail %s" % (label, name, str(e)[:70]), flush=True)
    return None


for path in sys.argv[1:]:
    b = open(path, "rb").read()
    h = header(b)
    print("%s %s" % (path.split("\\")[-1], h), flush=True)
    info = b[h["base"]:h["base"] + h["cbis"]]
    print("  info head=%s" % info[:24].hex(), flush=True)
    try_all("raw", info, h["ubis"])
    try_all("xor40", bytes(x ^ 0x40 for x in info), h["ubis"])
    if len(info) > 8:
        try_all("skip4", info[4:], h["ubis"])
        try_all("skip8", info[8:], h["ubis"])
