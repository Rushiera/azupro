"""扫一个目录（默认不递归）的所有 PE：谁按「序数」或「名字」导入 d3d9.dll。

用法：python probe_ord.py <dir> [recursive] [target.dll]
判据：命中行 = 文件 + 导入类型(import/delay) + ORDINAL n / NAME xxx。
"""
import os
import struct
import sys

TARGET_DEFAULT = "d3d9.dll"


def read_pe(path):
    with open(path, "rb") as f:
        data = f.read()
    if len(data) < 0x100 or data[:2] != b"MZ":
        return None
    e = struct.unpack_from("<I", data, 0x3C)[0]
    if data[e:e + 4] != b"PE\0\0":
        return None
    coff = e + 4
    nsec = struct.unpack_from("<H", data, coff + 2)[0]
    optsz = struct.unpack_from("<H", data, coff + 16)[0]
    opt = coff + 20
    plus = struct.unpack_from("<H", data, opt)[0] == 0x20B
    dd_off = opt + (112 if plus else 96)
    ndd = struct.unpack_from("<I", data, dd_off - 4)[0]
    dirs = [struct.unpack_from("<II", data, dd_off + i * 8) for i in range(min(ndd, 16))]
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
    return d[off:end if end >= 0 else off].decode("latin1", "replace")


def scan_one(path, target):
    pe = read_pe(path)
    if not pe:
        return []
    hits = []
    step = 8 if pe["plus"] else 4
    for kind, idx in (("import", 1), ("delay", 13)):
        if len(pe["dirs"]) <= idx or pe["dirs"][idx][0] == 0:
            continue
        off = rva2off(pe, pe["dirs"][idx][0])
        if off is None:
            continue
        d = pe["data"]
        i = 0
        while True:
            if kind == "import":
                o = off + i * 20
                oft, ts, fwd, namerva, ft = struct.unpack_from("<IIIII", d, o)
                thunk = oft or ft
                i += 1
                if namerva == 0:
                    break
            else:
                o = off + i * 32
                attrs, namerva, hmod, iat, intp, bound, unload, ts = struct.unpack_from("<IIIIIIII", d, o)
                thunk = intp
                i += 1
                if namerva == 0:
                    break
            no = rva2off(pe, namerva)
            if no is None:
                continue
            mod = cstr(pe, no)
            if mod.lower() != target:
                continue
            to = rva2off(pe, thunk)
            if to is None:
                hits.append((path, kind, "no-thunk"))
                continue
            j = 0
            while True:
                v = struct.unpack_from("<Q" if pe["plus"] else "<I", d, to + j * step)[0]
                if v == 0:
                    break
                if v & (1 << 63 if pe["plus"] else 1 << 31):
                    hits.append((path, kind, f"ORDINAL {v & 0xFFFF}"))
                else:
                    ent = rva2off(pe, (v + 2) & 0x7FFFFFFF)
                    nm = cstr(pe, ent) if ent is not None else "?"
                    hits.append((path, kind, f"NAME {nm}"))
                j += 1
    return hits


def main():
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:
        pass
    args = sys.argv[1:]
    recursive = False
    target = TARGET_DEFAULT
    roots = []
    for a in args:
        if a.lower() == "recursive":
            recursive = True
        elif ("\\" not in a and "/" not in a and a.lower().endswith(".dll")):
            target = a.lower()
        else:
            roots.append(a)
    root = " ".join(roots)
    target = target.lower()
    n = 0
    nhit = 0
    if os.path.isfile(root):
        walker = [(os.path.dirname(root), [], [os.path.basename(root)])]
    else:
        walker = os.walk(root) if recursive else [(root, [], [f for f in os.listdir(root) if os.path.isfile(os.path.join(root, f))])]
    for dp, _, fns in walker:
        for fn in fns:
            if not fn.lower().endswith((".dll", ".exe", ".ocx", ".cpl", ".node", ".so")):
                continue
            p = os.path.join(dp, fn)
            n += 1
            try:
                hits = scan_one(p, target)
            except Exception:
                continue
            for h in hits:
                nhit += 1
                print(f"{h[1]}\t{h[2]}\t{h[0]}")
    print(f"scanned={n} hits={nhit}")


if __name__ == "__main__":
    main()
