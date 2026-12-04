# -*- coding: utf-8 -*-
"""k91：按 RVA 直接读 PE 文件字节（看 .data 段静态槽的初值 = metadata token）。

用法：python k91_pe_read.py <pe> <rva_hex> [len]
"""
import struct
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

pe_path = sys.argv[1]
rva = int(sys.argv[2], 16)
n = int(sys.argv[3]) if len(sys.argv) > 3 else 64

with open(pe_path, "rb") as fh:
    head = fh.read(0x1000)

e_lfanew = struct.unpack_from("<I", head, 0x3C)[0]
nsec = struct.unpack_from("<H", head, e_lfanew + 6)[0]
opt_size = struct.unpack_from("<H", head, e_lfanew + 20)[0]
opt = e_lfanew + 24
sec_base = opt + opt_size
secs = []
for i in range(nsec):
    off = sec_base + i * 40
    name = head[off:off + 8].rstrip(b"\x00").decode("latin1")
    vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", head, off + 8)
    secs.append((name, vaddr, vsize, rawptr, rawsize))

for name, vaddr, vsize, rawptr, rawsize in secs:
    if vaddr <= rva < vaddr + max(vsize, rawsize):
        delta = rva - vaddr
        print("section  =", name, "vaddr", hex(vaddr), "rawptr", hex(rawptr),
              "rawsize", hex(rawsize), "delta", hex(delta))
        if delta >= rawsize:
            print("rva in virtual-only part (zero-filled)")
            raise SystemExit(0)
        with open(pe_path, "rb") as fh:
            fh.seek(rawptr + delta)
            b = fh.read(n)
        for base in range(0, len(b), 16):
            chunk = b[base:base + 16]
            print("  %08x  %-47s  %s" % (rva + base,
                                         " ".join("%02x" % c for c in chunk),
                                         "".join(chr(c) if 32 <= c < 127 else "." for c in chunk)))
        for base in range(0, len(b) - 7, 8):
            print("  qword @%08x = 0x%016x" % (rva + base,
                                               struct.unpack_from("<Q", b, base)[0]))
        raise SystemExit(0)
print("rva not mapped")
