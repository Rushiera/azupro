"""列 PE 导出表（名字 + 序数），用于对比新老 DLL 的导出契约。

用法：python probe_exports.py <dll> [<dll2> ...]
判据：两组导出名集合一致 → 契约未变。
"""
import struct
import sys


def read_pe(path):
    with open(path, "rb") as f:
        d = f.read()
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
    return {"d": d, "dirs": dirs, "sects": sects}


def r2o(pe, rva):
    for vaddr, vsize, rawptr, rawsize in pe["sects"]:
        if vaddr <= rva < vaddr + max(vsize, rawsize):
            return rawptr + (rva - vaddr)
    return None


def cstr(d, off):
    end = d.find(b"\0", off)
    return d[off:end if end >= 0 else off].decode("latin1", "replace")


def main():
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:
        pass
    for path in sys.argv[1:]:
        pe = read_pe(path)
        if not pe or not pe["dirs"] or pe["dirs"][0][0] == 0:
            print(f"{path}: no-export")
            continue
        d = pe["d"]
        off = r2o(pe, pe["dirs"][0][0])
        (chars, ts, maj, minv, namerva, base, nfunc, nnames, afunc, anames, aords) = struct.unpack_from("<IIHHIIIIIII", d, off)
        an_o = r2o(pe, anames)
        ao_o = r2o(pe, aords)
        names = []
        for i in range(nnames):
            nr = struct.unpack_from("<I", d, an_o + i * 4)[0]
            no = r2o(pe, nr)
            nm = cstr(d, no)
            ordv = struct.unpack_from("<H", d, ao_o + i * 2)[0]
            names.append((base + ordv, nm))
        names.sort()
        print(f"=== {path} base={base} nfunc={nfunc} nnames={nnames}")
        for o, nm in names:
            print(f"  {o}\t{nm}")


if __name__ == "__main__":
    main()
