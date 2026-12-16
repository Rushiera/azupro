# -*- coding: utf-8 -*-
"""DXBC RDEF 解析：从 DXBC 里出 cbuffer 名 / 变量名 / 绑定资源名 / program 类型。

用法：py-run k335_dxbc_rdef.py <file.dxbc> [more.dxbc ...]
"""
import struct
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def cstr(buf, off):
    if off <= 0 or off >= len(buf):
        return ""
    end = buf.find(b"\0", off)
    if end < 0:
        end = len(buf)
    return buf[off:end].decode("utf-8", "replace")


def parse(path):
    buf = open(path, "rb").read()
    if buf[:4] != b"DXBC":
        print("not DXBC:", path)
        return
    total = struct.unpack_from("<I", buf, 24)[0]
    nch = struct.unpack_from("<I", buf, 28)[0]
    chunks = {}
    for i in range(nch):
        off = struct.unpack_from("<I", buf, 32 + i * 4)[0]
        four = buf[off:off + 4].decode("ascii", "replace")
        sz = struct.unpack_from("<I", buf, off + 4)[0]
        chunks[four] = buf[off + 8:off + 8 + sz]
    print("== %s  total=%d chunks=%s" % (path.split("\\")[-1], total, list(chunks.keys())))

    rdef = chunks.get("RDEF")
    if not rdef:
        print("  no RDEF")
        return
    nb = struct.unpack_from("<I", rdef, 0)[0]
    boff = struct.unpack_from("<I", rdef, 4)[0]
    nr = struct.unpack_from("<I", rdef, 8)[0]
    roff = struct.unpack_from("<I", rdef, 12)[0]
    minor, major = rdef[16], rdef[17]
    ptype = struct.unpack_from("<H", rdef, 18)[0]
    creator = struct.unpack_from("<I", rdef, 24)[0]
    print("  program: %s_%d_%d  creator=%r" % ({0: "ps", 1: "vs", 2: "gs", 3: "hs", 4: "ds", 5: "cs"}.get(ptype, ptype), major, minor, cstr(rdef, creator)))
    print("  cbuffers: %d" % nb)
    for i in range(nb):
        o = boff + i * 24
        nameoff = struct.unpack_from("<I", rdef, o)[0]
        nvar = struct.unpack_from("<I", rdef, o + 4)[0]
        varoff = struct.unpack_from("<I", rdef, o + 8)[0]
        size = struct.unpack_from("<I", rdef, o + 12)[0]
        flags = struct.unpack_from("<I", rdef, o + 16)[0]
        ctype = struct.unpack_from("<I", rdef, o + 20)[0]
        print("    cb[%d] %-28s size=%d vars=%d flags=0x%x type=%d" % (i, cstr(rdef, nameoff), size, nvar, flags, ctype))
        for j in range(min(nvar, 40)):
            vo = varoff + j * 24
            vn = struct.unpack_from("<I", rdef, vo)[0]
            vstart = struct.unpack_from("<I", rdef, vo + 4)[0]
            vsize = struct.unpack_from("<I", rdef, vo + 8)[0]
            vflags = struct.unpack_from("<I", rdef, vo + 12)[0]
            print("        %-36s offset=%-4d size=%-3d flags=0x%x" % (cstr(rdef, vn), vstart, vsize, vflags))
    print("  bound resources: %d" % nr)
    for i in range(min(nr, 40)):
        o = roff + i * 32
        nameoff = struct.unpack_from("<I", rdef, o)[0]
        typ = struct.unpack_from("<I", rdef, o + 4)[0]
        ret = struct.unpack_from("<I", rdef, o + 8)[0]
        dim = struct.unpack_from("<I", rdef, o + 12)[0]
        ns = struct.unpack_from("<I", rdef, o + 16)[0]
        idx = struct.unpack_from("<I", rdef, o + 20)[0]
        cnt = struct.unpack_from("<I", rdef, o + 24)[0]
        print("    res[%d] %-36s type=%d dim=%d bind=[%d..%d] ret=%d ns=%d" % (
            i, cstr(rdef, nameoff), typ, dim, idx, idx + cnt - 1, ret, ns))


for p in sys.argv[1:]:
    parse(p)
