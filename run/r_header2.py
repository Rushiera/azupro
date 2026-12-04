# -*- coding: utf-8 -*-
"""手写解析 UnityFS（.r）头 + 尝试解压 blocksInfo —— 判「到底是不是真加密」。

为什么要手写：UnityPy 只要看到 flags&0x200/0x400 就直接抛 LookupError，
不尝试解压。先独立判定 blocksInfo 是否可解，再决定要不要找 key。

用法：py-run r_header2.py <file.r> [...]
"""
import struct
import sys

import lz4.block

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


class Rd:
    def __init__(self, b):
        self.b = b
        self.p = 0

    def cstr(self):
        e = self.b.index(b"\0", self.p)
        s = self.b[self.p:e]
        self.p = e + 1
        return s

    def u32be(self):
        v = struct.unpack_from(">I", self.b, self.p)[0]
        self.p += 4
        return v

    def i64be(self):
        v = struct.unpack_from(">q", self.b, self.p)[0]
        self.p += 8
        return v

    def take(self, n):
        s = self.b[self.p:self.p + n]
        self.p += n
        return s


def parse(path):
    b = open(path, "rb").read()
    r = Rd(b)
    sig = r.cstr()
    ver = r.u32be()
    uver = r.cstr()
    urev = r.cstr()
    size = r.i64be()
    cbis = r.u32be()
    ubis = r.u32be()
    flags = r.u32be()
    print("file=%s bytes=%d" % (path, len(b)))
    print("  sig=%r version=%#x unity=%r rev=%r size=%d cbis=%d ubis=%d flags=%#x"
          % (sig, ver, uver, urev, size, cbis, ubis, flags), flush=True)
    print("  flags&0x3f(compress)=%#x  &0x40=%#x &0x80=%#x &0x200=%#x &0x400=%#x"
          % (flags & 0x3F, flags & 0x40, flags & 0x80, flags & 0x200, flags & 0x400), flush=True)
    if ver >= 7:
        padded = (r.p + 15) // 16 * 16
        r.p = padded
    info = r.take(cbis)
    print("  blocksInfo bytes=%d head=%s" % (len(info), info[:32].hex()), flush=True)
    comp = flags & 0x3F
    if comp == 0:
        dec = info
    elif comp in (2, 3):
        try:
            dec = lz4.block.decompress(info, uncompressed_size=ubis)
        except Exception as e:
            print("  LZ4 FAIL: %r" % (e,))
            dec = None
    else:
        print("  comp=%d (LZMA/其它) 未解" % comp)
        dec = None
    if dec is not None:
        print("  DECOMP OK len=%d head=%s" % (len(dec), dec[:48].hex()), flush=True)
        print("  ascii:", "".join(chr(c) if 32 <= c < 127 else "." for c in dec[:64]), flush=True)


for p in sys.argv[1:]:
    try:
        parse(p)
    except Exception as e:
        print("ERR %s %r" % (p, e))
