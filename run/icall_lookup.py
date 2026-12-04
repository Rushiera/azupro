# -*- coding: utf-8 -*-
"""在 PE 里给定字符串的文件偏移，找它的 VA 作为 qword 出现的位置（找 icall 注册表项）。

用法：py-run icall_lookup.py <dll> <string_file_off_hex> [window]
判据：命中处附近通常是一条 16/24 字节表项 { name, func, sig }；func 即 native 实现指针（VA）。
"""
import struct
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def load(path):
    data = open(path, "rb").read()
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    nsec = struct.unpack_from("<H", data, pe + 6)[0]
    optsz = struct.unpack_from("<H", data, pe + 20)[0]
    opt = pe + 24
    magic = struct.unpack_from("<H", data, opt)[0]
    ib = struct.unpack_from("<Q", data, opt + 24)[0] if magic == 0x20B else struct.unpack_from("<I", data, opt + 28)[0]
    so = opt + optsz
    secs = []
    for i in range(nsec):
        o = so + 40 * i
        name = data[o:o + 8].rstrip(b"\0").decode("ascii", "replace")
        vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", data, o + 8)
        secs.append((name, vaddr, vsize, rawptr, rawsize))
    return data, secs, ib


def off2rva(secs, off):
    for name, vaddr, vsize, rawptr, rawsize in secs:
        if rawptr <= off < rawptr + rawsize:
            return vaddr + (off - rawptr), name
    return None, None


path, off_s = sys.argv[1], sys.argv[2]
win = int(sys.argv[3]) if len(sys.argv) > 3 else 48
data, secs, ib = load(path)
off = int(off_s, 16)
rva, seg = off2rva(secs, off)
print("string file_off=%#x rva=%#x va=%#x seg=%s" % (off, rva, ib + rva, seg))
target = ib + rva
nb = struct.pack("<Q", target)
hits = []
i = 0
while True:
    j = data.find(nb, i)
    if j < 0:
        break
    hits.append(j)
    i = j + 1
    if len(hits) >= 20:
        break
print("qword-ref hits=%d" % len(hits))
for h in hits[:20]:
    hr, hs = off2rva(secs, h)
    print("  at file=%#x rva=%#x seg=%s" % (h, hr, hs))
    lo = max(0, h - win)
    hi = min(len(data), h + win)
    for k in range(lo, hi, 8):
        q = struct.unpack_from("<Q", data, k)[0]
        tag = ""
        if q == target:
            tag = "  <== name ptr"
        elif ib <= q < ib + 0x4000000:
            tag = "  (va in image, rva=%#x)" % (q - ib)
        print("    +%+04d %#x: %#018x%s" % (k - h, k, q, tag))
