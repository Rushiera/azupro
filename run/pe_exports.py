# -*- coding: utf-8 -*-
"""列出 PE 导出函数名（导出目录 DataDirectory[0]）。用法：python pe_exports.py <pe>"""
import struct
import sys


def rva2off(rva, secs, hdr):
    for va, vsz, ro, rs in secs:
        if va <= rva < va + max(vsz, rs):
            return ro + (rva - va)
    return rva if rva < hdr else None


def main():
    b = open(sys.argv[1], "rb").read()
    pe = struct.unpack_from("<I", b, 0x3C)[0]
    coff = pe + 4
    nsec, = struct.unpack_from("<H", b, coff + 2)
    opt_sz, = struct.unpack_from("<H", b, coff + 16)
    opt = coff + 20
    p32p = struct.unpack_from("<H", b, opt)[0] == 0x20B
    dd = opt + (112 if p32p else 96)
    hdr = struct.unpack_from("<I", b, opt + 60)[0]
    secs = []
    so = opt + opt_sz
    for i in range(nsec):
        o = so + i * 40
        vsz, va, rs, ro = struct.unpack_from("<IIII", b, o + 8)
        secs.append((va, vsz, ro, rs))
    erva, esz = struct.unpack_from("<II", b, dd)
    if not erva:
        print("no exports")
        return
    eo = rva2off(erva, secs, hdr)
    (flags, ts, maj, mnr, name_rva, base, nfunc, nname,
     afunc, aname, aord) = struct.unpack_from("<IIHHIIIIIII", b, eo)
    print("dll_base=%d funcs=%d names=%d size=%d" % (base, nfunc, nname, len(b)))
    no = rva2off(aname, secs, hdr)
    oo = rva2off(aord, secs, hdr)
    fo = rva2off(afunc, secs, hdr)
    for i in range(nname):
        nr, = struct.unpack_from("<I", b, no + i * 4)
        ord_, = struct.unpack_from("<H", b, oo + i * 2)
        fr, = struct.unpack_from("<I", b, fo + ord_ * 4)
        o = rva2off(nr, secs, hdr)
        e = b.find(b"\x00", o)
        nm = b[o:e].decode("latin-1", "replace")
        print("  %-32s ord=%-4d rva=%#x %s" % (nm, ord_, fr, "(forwarded)" if erva <= fr < erva + esz else ""))


if __name__ == "__main__":
    main()
