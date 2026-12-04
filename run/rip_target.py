# -*- coding: utf-8 -*-
"""反汇编按 RVA 的一段，并把每条 RIP 相对内存操作数的**目标 RVA**算出来。

用法：py-run rip_target.py <dll> <rva_hex> [bytes]
为什么需要它：disasm_rva.py 只给 `[rip + disp]`，目标地址要人肉加；
`mov rcx,[rip+X]` 的 X 决定「静态字段 / 元数据 usage 槽」的精确位置。
"""
import struct
import sys

import capstone

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def load_sections(path):
    data = open(path, "rb").read()
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe:pe + 4] != b"PE\0\0":
        raise SystemExit("ERR|NOT_PE|%s" % path)
    nsec = struct.unpack_from("<H", data, pe + 6)[0]
    optsz = struct.unpack_from("<H", data, pe + 20)[0]
    opt = pe + 24
    magic = struct.unpack_from("<H", data, opt)[0]
    imagebase = struct.unpack_from("<Q", data, opt + 24)[0] if magic == 0x20B else struct.unpack_from("<I", data, opt + 28)[0]
    secs = []
    so = opt + optsz
    for i in range(nsec):
        o = so + 40 * i
        name = data[o:o + 8].rstrip(b"\0").decode("ascii", "replace")
        vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", data, o + 8)
        secs.append((name, vaddr, vsize, rawptr, rawsize))
    return data, secs, imagebase


def off_of(secs, rva):
    for name, vaddr, vsize, rawptr, rawsize in secs:
        if vaddr <= rva < vaddr + max(vsize, rawsize):
            return rawptr + (rva - vaddr), name
    return None, None


def main():
    path = sys.argv[1]
    rva = int(sys.argv[2], 16)
    nbytes = int(sys.argv[3]) if len(sys.argv) > 3 else 128
    data, secs, ib = load_sections(path)
    off, seg = off_of(secs, rva)
    if off is None:
        print("ERR|NOT_MAPPED")
        return
    code = data[off:off + nbytes]
    print("file=%s imagebase=%#x rva=%#x seg=%s" % (path, ib, rva, seg))
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    for insn in md.disasm(code, rva):
        extra = ""
        try:
            for op in insn.operands:
                if op.type == capstone.x86.X86_OP_MEM and op.mem.base == capstone.x86.X86_REG_RIP:
                    tgt = insn.address + insn.size + op.mem.disp
                    extra = "   ; riprel-> rva=%#x ida_va=%#x" % (tgt, ib + tgt)
        except Exception:
            pass
        print("  %08X  %-20s %s %s%s" % (insn.address, insn.bytes.hex(), insn.mnemonic, insn.op_str, extra))
        if insn.mnemonic in ("ret", "int3", "jmp") and insn.address > rva + 40:
            break


main()
