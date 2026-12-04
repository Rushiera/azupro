# -*- coding: utf-8 -*-
"""按 RVA 在 .pdata（x64 异常目录）里查它所属函数的 [begin,end)。
用法：py-run pdata_lookup.py <dll> <rva_hex> [rva_hex ...]
为什么：IL2CPP 方法中部（如 call 点）要反查「这是哪个函数」时，
IDA 库可能没定义函数，但 .pdata 一定有每条函数边界记录（12 B/条）。
"""
import struct
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def load_sections(path):
    data = open(path, "rb").read()
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe:pe + 4] != b"PE\0\0":
        raise SystemExit("ERR|NOT_PE")
    nsec = struct.unpack_from("<H", data, pe + 6)[0]
    optsz = struct.unpack_from("<H", data, pe + 20)[0]
    so = pe + 24 + optsz
    secs = []
    for i in range(nsec):
        o = so + 40 * i
        name = data[o:o + 8].rstrip(b"\0").decode("ascii", "replace")
        vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", data, o + 8)
        secs.append((name, vaddr, vsize, rawptr, rawsize))
    return data, secs


def main():
    path = sys.argv[1]
    targets = [int(x, 16) for x in sys.argv[2:]]
    data, secs = load_sections(path)
    seg = {s[0]: s for s in secs}
    name, vaddr, vsize, rawptr, rawsize = seg[".pdata"]
    n = rawsize // 12
    print("pdata entries=%d range=%#x..%#x" % (n, vaddr, vaddr + vsize))
    res = {}
    for i in range(n):
        o = rawptr + i * 12
        b, e, u = struct.unpack_from("<III", data, o)
        for t in targets:
            if b <= t < e:
                res.setdefault(t, []).append((b, e))
    for t in targets:
        hit = res.get(t, [])
        print("rva=%#x -> %s" % (t, [("begin=%#x" % b, "end=%#x" % e, "size=%d" % (e - b)) for b, e in hit] or "NOT FOUND"))


main()
