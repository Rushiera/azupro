# -*- coding: utf-8 -*-
"""k91：按 RVA 线性反汇编（看 call 立即数 / 静态槽 id）。

用法：python k91_disasm.py <pe> <rva_hex> [count] [step]
count 默认 120；step 跳过开头指令数（默认 0）。
"""
import struct
import sys

from capstone import CS_ARCH_X86, CS_MODE_64, Cs

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

pe_path = sys.argv[1]
rva = int(sys.argv[2], 16)
count = int(sys.argv[3]) if len(sys.argv) > 3 else 120
step = int(sys.argv[4]) if len(sys.argv) > 4 else 0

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


def rva_to_off(r):
    for name, vaddr, vsize, rawptr, rawsize in secs:
        if vaddr <= r < vaddr + max(vsize, rawsize):
            delta = r - vaddr
            if delta >= rawsize:
                return None
            return rawptr + delta
    return None


off = rva_to_off(rva)
if off is None:
    print("rva not mapped:", hex(rva))
    raise SystemExit(2)

N = 4096
with open(pe_path, "rb") as fh:
    fh.seek(off)
    code = fh.read(N)

md = Cs(CS_ARCH_X86, CS_MODE_64)
md.detail = True
seen = 0
printed = 0
for ins in md.disasm(code, 0x180000000 + rva):
    seen += 1
    if seen <= step:
        continue
    raw = " ".join("%02x" % b for b in ins.bytes)
    print("%08x  %-24s  %-8s %s" % (ins.address, raw, ins.mnemonic, ins.op_str))
    printed += 1
    if printed >= count:
        break
