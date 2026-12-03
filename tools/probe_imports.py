"""扫描 PE 的导入/导出表：找出谁按序数导入 d3d9.dll，以及 d3d9.dll 是否有序数 137。

用法：
  python probe_imports.py exports <dll>                      # 导出表：Base / 函数数 / 序数范围 / 指定序数是否存在
  python probe_imports.py imports <dir> [<target.dll>]       # 递归扫目录 DLL，列出导入 target 的模块与序数/名字
判据：命中行给出 文件:导入模块:序数/名字；导出表给出 maxOrdinal。
"""
import json
import os
import struct
import sys


def read_pe(path):
    with open(path, "rb") as f:
        data = f.read()
    if data[:2] != b"MZ":
        return None
    e = struct.unpack_from("<I", data, 0x3C)[0]
    if data[e:e + 4] != b"PE\0\0":
        return None
    coff = e + 4
    machine, nsec = struct.unpack_from("<HH", data, coff)
    optsz = struct.unpack_from("<H", data, coff + 16)[0]
    opt = coff + 20
    magic = struct.unpack_from("<H", data, opt)[0]
    plus = magic == 0x20B
    dd_off = opt + (112 if plus else 96)
    ndd = struct.unpack_from("<I", data, dd_off - 4)[0]
    dirs = []
    for i in range(min(ndd, 16)):
        rva, size = struct.unpack_from("<II", data, dd_off + i * 8)
        dirs.append((rva, size))
    sects = []
    so = opt + optsz
    for i in range(nsec):
        s = so + i * 40
        vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", data, s + 8)
        sects.append((vaddr, vsize, rawptr, rawsize))
    return {"data": data, "dirs": dirs, "sects": sects, "plus": plus}


def rva2off(pe, rva):
    for vaddr, vsize, rawptr, rawsize in pe["sects"]:
        if vaddr <= rva < vaddr + max(vsize, rawsize):
            return rawptr + (rva - vaddr)
    return None


def cstr(pe, off, limit=256):
    d = pe["data"]
    end = d.find(b"\0", off, off + limit)
    if end < 0:
        end = off
    return d[off:end].decode("latin1", "replace")


def do_exports(path, probes):
    pe = read_pe(path)
    if not pe:
        print("NOT_PE", path)
        return
    if len(pe["dirs"]) < 1 or pe["dirs"][0][0] == 0:
        print("NO_EXPORT_DIR", path)
        return
    off = rva2off(pe, pe["dirs"][0][0])
    if off is None:
        print("BAD_EXPORT_RVA", path)
        return
    d = pe["data"]
    (chars, ts, maj, minv, namerva, base, nfunc, nnames,
     afunc, anames, aords) = struct.unpack_from("<IIHHIIIIIII", d, off)
    print(json.dumps({
        "file": path, "base": base, "numFunctions": nfunc, "numNames": nnames,
        "maxOrdinal": base + nfunc - 1,
    }, ensure_ascii=False))
    afo = rva2off(pe, afunc)
    if afo:
        for p in probes:
            idx = p - base
            if 0 <= idx < nfunc:
                fo = rva2off(pe, afunc + idx * 4)
                fwd = struct.unpack_from("<I", d, fo)[0] if fo is not None else 0
                print(f"  probe_ordinal {p}: PRESENT (funcrva=0x{fwd:X})")
            else:
                print(f"  probe_ordinal {p}: ABSENT")


def do_imports(path, targets):
    pe = read_pe(path)
    if not pe:
        return
    if len(pe["dirs"]) < 2 or pe["dirs"][1][0] == 0:
        return
    off = rva2off(pe, pe["dirs"][1][0])
    if off is None:
        return
    d = pe["data"]
    i = 0
    while True:
        o = off + i * 20
        (oft, ts, fwd, name_rva, ft) = struct.unpack_from("<IIIII", d, o)
        if name_rva == 0:
            break
        no = rva2off(pe, name_rva)
        modname = cstr(pe, no) if no is not None else "?"
        i += 1
        if modname.lower() not in targets:
            continue
        print(f"IMPORT_D3D9 file={path} module={modname}")
        thunk = oft or ft
        to = rva2off(pe, thunk)
        if to is None:
            print("  (no thunk)")
            continue
        j = 0
        step = 8 if pe["plus"] else 4
        while True:
            v = struct.unpack_from("<Q" if pe["plus"] else "<I", d, to + j * step)[0]
            if v == 0:
                break
            if v & (1 << 63 if pe["plus"] else 1 << 31):
                print(f"  ORDINAL {v & 0xFFFF}")
            else:
                ent = rva2off(pe, (v + 2) & 0x7FFFFFFF)
                nm = cstr(pe, ent) if ent is not None else "?"
                print(f"  NAME {nm}")
            j += 1


def main():
    cmd = sys.argv[1]
    if cmd == "exports":
        do_exports(sys.argv[2], [int(x) for x in sys.argv[3:]])
    else:
        root = sys.argv[2]
        targets = {t.lower() for t in sys.argv[3:]} or {"d3d9.dll"}
        n = 0
        for dp, _, fns in os.walk(root):
            for fn in fns:
                if not fn.lower().endswith((".dll", ".exe", ".node")):
                    continue
                p = os.path.join(dp, fn)
                n += 1
                try:
                    do_imports(p, targets)
                except Exception as ex:
                    print(f"ERR {p} {ex}")
        print(f"scanned={n}")


if __name__ == "__main__":
    main()
