# -*- coding: utf-8 -*-
"""打印某个 PE 对指定 DLL 的导入函数名（含 delay-import）。
用法：python pe_import_funcs.py <pe> <dll 名子串> [<dll 名子串> ...]
"""
import struct
import sys


def rva_to_off(rva, secs, hdr):
    for va, vsz, raw_off, raw_sz in secs:
        if va <= rva < va + max(vsz, raw_sz):
            return raw_off + (rva - va)
    return rva if rva < hdr else None


def cstr(b, off):
    if off is None or off >= len(b):
        return None
    e = b.find(b"\x00", off)
    return b[off:(len(b) if e < 0 else e)].decode("latin-1", "replace")


def main():
    path, wanted = sys.argv[1], [w.lower() for w in sys.argv[2:]]
    b = open(path, "rb").read()
    pe = struct.unpack_from("<I", b, 0x3C)[0]
    coff = pe + 4
    nsec, = struct.unpack_from("<H", b, coff + 2)
    opt_sz, = struct.unpack_from("<H", b, coff + 16)
    opt = coff + 20
    p32p = struct.unpack_from("<H", b, opt)[0] == 0x20B
    dd = opt + (112 if p32p else 96)
    hdr = struct.unpack_from("<I", b, opt + 60)[0]
    ndirs = struct.unpack_from("<I", b, dd - 4)[0]
    dirs = [struct.unpack_from("<II", b, dd + i * 8) for i in range(min(ndirs, 16))]
    secs = []
    so = opt + opt_sz
    for i in range(nsec):
        o = so + i * 40
        vsz, va, rsz, roff = struct.unpack_from("<IIII", b, o + 8)
        secs.append((va, vsz, roff, rsz))

    step = 8 if p32p else 4
    fmt = "<Q" if p32p else "<I"

    for label, idx in (("import", 1), ("delay", 13)):
        if idx >= len(dirs) or not dirs[idx][0]:
            continue
        off = rva_to_off(dirs[idx][0], secs, hdr)
        i = 0
        while off:
            o = off + i * 20
            if o + 20 > len(b):
                break
            oft, ts, fc, name_rva, ft = struct.unpack_from("<IIIII", b, o)
            if not (oft or name_rva or ft):
                break
            dll = cstr(b, rva_to_off(name_rva, secs, hdr)) or "?"
            if any(w in dll.lower() for w in wanted):
                print("[%s] %s" % (label, dll))
                toff = rva_to_off(oft or ft, secs, hdr)
                k = 0
                while toff:
                    v, = struct.unpack_from(fmt, b, toff)
                    if v == 0:
                        break
                    if not (v >> (63 if p32p else 31)):  # 按名导入
                        no = rva_to_off((v & 0x7FFFFFFF) + 2, secs, hdr)
                        print("    %s" % cstr(b, no))
                    else:
                        print("    [ordinal %d]" % (v & 0xFFFF))
                    toff += step
                    k += 1
            i += 1


if __name__ == "__main__":
    main()
