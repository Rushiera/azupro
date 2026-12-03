# -*- coding: utf-8 -*-
"""读 ws2_32 导出：目标函数的 RVA + 文件内前 N 字节（用于判 inline hook 的指令边界）。

用法：python pe_ws2.py <ws2_32.dll> [recv,WSARecv,...]
只读；不碰运行中的进程。
"""
import struct
import sys


def rva2off(rva, secs, hdr):
    for va, vsz, ro, rs in secs:
        if va <= rva < va + max(vsz, rs):
            return ro + (rva - va)
    return rva if rva < hdr else None


def main():
    path = sys.argv[1]
    want = (sys.argv[2] if len(sys.argv) > 2 else "recv,WSARecv,recvfrom,WSARecvFrom").split(",")
    b = open(path, "rb").read()
    pe = struct.unpack_from("<I", b, 0x3C)[0]
    coff = pe + 4
    nsec, = struct.unpack_from("<H", b, coff + 2)
    opt_sz, = struct.unpack_from("<H", b, coff + 16)
    opt = coff + 20
    p32p = struct.unpack_from("<H", b, opt)[0] == 0x20B
    dd = opt + (112 if p32p else 96)
    imgbase = struct.unpack_from("<Q", b, opt + 24)[0] if p32p else struct.unpack_from("<I", b, opt + 28)[0]
    secs = []
    so = opt + opt_sz
    for i in range(nsec):
        o = so + i * 40
        vsz, va, rs, ro = struct.unpack_from("<IIII", b, o + 8)
        secs.append((va, vsz, ro, rs))
    erva, esz = struct.unpack_from("<II", b, dd)
    eo = rva2off(erva, secs, hdr=0)
    (flags, ts, maj, mnr, name_rva, base, nfunc, nname,
     afunc, aname, aord) = struct.unpack_from("<IIHHIIIIIII", b, eo)
    no = rva2off(aname, secs, 0)
    oo = rva2off(aord, secs, 0)
    fo = rva2off(afunc, secs, 0)
    print("imgbase=%#x funcs=%d names=%d" % (imgbase, nfunc, nname))
    seen = {}
    for i in range(nname):
        nr, = struct.unpack_from("<I", b, no + i * 4)
        ord_, = struct.unpack_from("<H", b, oo + i * 2)
        fr, = struct.unpack_from("<I", b, fo + ord_ * 4)
        o = rva2off(nr, secs, 0)
        e = b.find(b"\x00", o)
        nm = b[o:e].decode("latin-1", "replace")
        seen[nm] = fr
    for w in want:
        fr = seen.get(w)
        if fr is None:
            print("  %-16s MISSING" % w)
            continue
        off = rva2off(fr, secs, 0)
        head = b[off:off + 32] if off is not None else b""
        print("  %-16s rva=%#x va=%#x head=%s" % (w, fr, imgbase + fr, head.hex()))


if __name__ == "__main__":
    main()
