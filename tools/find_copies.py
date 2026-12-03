"""全盘找指定文件名的副本，并给出 PE 导出表摘要（base / numFunctions / maxOrdinal）。

用法：python find_copies.py <root> <filename>
判据：命中行 = size / base / numFunc / maxOrd / path；不存在的目录跳过。
"""
import os
import struct
import sys

SKIP = {"$recycle.bin", "system volume information", "windows", "winsxs", "driverstore"}


def pe_exports(path):
    try:
        with open(path, "rb") as f:
            d = f.read(2 * 1024 * 1024)
        if d[:2] != b"MZ":
            return None
        e = struct.unpack_from("<I", d, 0x3C)[0]
        if d[e:e + 4] != b"PE\0\0":
            return None
        coff = e + 4
        nsec = struct.unpack_from("<H", d, coff + 2)[0]
        optsz = struct.unpack_from("<H", d, coff + 16)[0]
        opt = coff + 20
        plus = struct.unpack_from("<H", d, opt)[0] == 0x20B
        dd = opt + (112 if plus else 96)
        ndd = struct.unpack_from("<I", d, dd - 4)[0]
        dirs = [struct.unpack_from("<II", d, dd + i * 8) for i in range(min(ndd, 16))]
        sects = []
        so = opt + optsz
        for i in range(nsec):
            s = so + i * 40
            vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", d, s + 8)
            sects.append((vaddr, vsize, rawptr, rawsize))

        def r2o(rva):
            for vaddr, vsize, rawptr, rawsize in sects:
                if vaddr <= rva < vaddr + max(vsize, rawsize):
                    return rawptr + (rva - vaddr)
            return None

        if not dirs or dirs[0][0] == 0:
            return None
        off = r2o(dirs[0][0])
        if off is None:
            return None
        (chars, ts, maj, minv, namerva, base, nfunc, nnames, afunc, anames, aords) = struct.unpack_from("<IIHHIIIIIII", d, off)
        return {"base": base, "nfunc": nfunc, "maxord": base + nfunc - 1, "nnames": nnames}
    except Exception:
        return None


def main():
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:
        pass
    root = sys.argv[1]
    fname = sys.argv[2].lower()
    n = 0
    for dp, dns, fns in os.walk(root):
        dns[:] = [x for x in dns if x.lower() not in SKIP]
        for fn in fns:
            if fn.lower() != fname:
                continue
            p = os.path.join(dp, fn)
            n += 1
            sz = os.path.getsize(p)
            ex = pe_exports(p)
            exs = f"base={ex['base']} nfunc={ex['nfunc']} maxOrd={ex['maxord']} nnames={ex['nnames']}" if ex else "no-export"
            print(f"{sz}\t{exs}\t{p}")
    print(f"found={n}")


if __name__ == "__main__":
    main()
