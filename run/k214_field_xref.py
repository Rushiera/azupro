# -*- coding: utf-8 -*-
"""扫指定 RVA 区间内的指令，找「对象字段位移 == target」的访问点（capstone 直读，不依赖 Hex-Rays）。

用途：Hex-Rays 反编译失败的方法（如 TcpSocket.ToReceive）仍要判「它是不是读了某个字段」。
用法：
  python k214_field_xref.py <dll> <rva_hex> <size> [target_hex=110] [max_hits=50]
输出：每行 `RVA 指令文本`；末行 `HITS=<n>`。
"""
import sys

import capstone
import pefile

if len(sys.argv) < 4:
    print("usage: k214_field_xref.py <dll> <rva_hex> <size> [target_hex=110] [max_hits=50]")
    raise SystemExit(2)

dll = sys.argv[1]
rva = int(sys.argv[2], 16)
size = int(sys.argv[3], 0)
target = int(sys.argv[4], 16) if len(sys.argv) > 4 else 0x110
max_hits = int(sys.argv[5]) if len(sys.argv) > 5 else 50

pe = pefile.PE(dll, fast_load=True)


def rva_to_off(r):
    for sec in pe.sections:
        va = sec.VirtualAddress
        vs = max(sec.Misc_VirtualSize, sec.SizeOfRawData)
        if va <= r < va + vs:
            return sec.PointerToRawData + (r - va)
    return None


off = rva_to_off(rva)
if off is None:
    print("ERR|RVA_NOT_MAPPED|%x" % rva)
    raise SystemExit(1)

with open(dll, "rb") as fh:
    fh.seek(off)
    code = fh.read(size)

md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
md.detail = True

hits = 0
for ins in md.disasm(code, rva):
    for op in ins.operands:
        if op.type != capstone.x86.X86_OP_MEM:
            continue
        d = op.mem.disp
        if d == target or d == target + 0x180000000 or (d & 0xFFFFFFFF) == target:
            print("%08x  %s %s" % (ins.address, ins.mnemonic, ins.op_str))
            hits += 1
            break
    if hits >= max_hits:
        break

print("HITS=%d" % hits)
