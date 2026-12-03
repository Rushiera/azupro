# -*- coding: utf-8 -*-
"""反汇编 GameAssembly.dll 指定 RVA 处的代码（只读）。

用法：python disasm_at.py <GameAssembly.dll> <rva_hex> [n_bytes] [n_insn]
依赖：capstone（缺失时打印提示并退出，不猜字节）
判据：方法体在 .text，文件字节即内存字节（该模块未加壳）。
"""
import struct
import sys


def sections(b):
    pe = struct.unpack_from("<I", b, 0x3C)[0]
    coff = pe + 4
    nsec, = struct.unpack_from("<H", b, coff + 2)
    opt_sz, = struct.unpack_from("<H", b, coff + 16)
    opt = coff + 20
    secs = []
    so = opt + opt_sz
    for i in range(nsec):
        o = so + i * 40
        name = b[o:o + 8].rstrip(b"\x00").decode("latin-1")
        vsz, va, rs, ro = struct.unpack_from("<IIII", b, o + 8)
        secs.append((name, va, vsz, ro, rs))
    return secs


def rva2off(rva, secs):
    for name, va, vsz, ro, rs in secs:
        if va <= rva < va + max(vsz, rs):
            return ro + (rva - va), name
    return None, None


def main():
    path = sys.argv[1]
    rva = int(sys.argv[2], 16)
    nbytes = int(sys.argv[3]) if len(sys.argv) > 3 else 256
    ninsn = int(sys.argv[4]) if len(sys.argv) > 4 else 60
    b = open(path, "rb").read()
    secs = sections(b)
    off, sec = rva2off(rva, secs)
    if off is None:
        print("RVA %#x not in any section" % rva)
        return
    code = b[off:off + nbytes]
    print("rva=%#x section=%s file_off=%#x bytes=%d" % (rva, sec, off, len(code)))
    print("hex=%s" % code[:64].hex())
    try:
        from capstone import Cs, CS_ARCH_X86, CS_MODE_64
    except Exception as e:
        print("capstone unavailable: %r" % (e,))
        return
    md = Cs(CS_ARCH_X86, CS_MODE_64)
    md.detail = False
    n = 0
    for ins in md.disasm(code, rva):
        print("  %#010x  %-24s %s %s" % (ins.address, ins.bytes.hex(), ins.mnemonic, ins.op_str))
        n += 1
        if n >= ninsn:
            break


if __name__ == "__main__":
    main()
