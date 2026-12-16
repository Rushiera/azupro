# -*- coding: utf-8 -*-
"""反汇编 ws2_32 导出函数头部 —— 给 inline_hook 的 copy_len 提供「指令边界」依据。

为什么存在：`inline_hook(target, hook, copy_len)` 会把目标函数前 copy_len 字节整段抄到
trampoline 再跳回。copy_len 若切在一条指令中间，trampoline 里就是半条指令 —— 调用即
AV（v8 实测：`WSARecv` copy_len=18 一调即 0xC0000005）。本脚本用 capstone 逐条列出
指令边界，取「≥ 需求值的最小边界」作为 copy_len。

用法:
  py-run workspace:azupro/raw/azupro/agent/disasm_ws2.py [dll] [导出名 ...]
  缺省 dll = C:\\Windows\\System32\\ws2_32.dll，导出 = recv / WSARecv / recvfrom / WSARecvFrom
判据: 每个导出打印 cum（累计字节）与指令边界；copy_len 必须是其中某个 cum 值。
"""
import struct
import sys

try:
    import capstone
except Exception:
    print("ERR|NO_CAPSTONE|需要 capstone（tools/bench/python 已装）")
    sys.exit(2)


def load_pe(path):
    data = open(path, "rb").read()
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe:pe + 4] != b"PE\0\0":
        raise SystemExit("ERR|NOT_PE|%s" % path)
    nsec = struct.unpack_from("<H", data, pe + 6)[0]
    optsz = struct.unpack_from("<H", data, pe + 20)[0]
    opt = pe + 24
    magic = struct.unpack_from("<H", data, opt)[0]
    dd = opt + (112 if magic == 0x20B else 96)
    exp_rva = struct.unpack_from("<I", data, dd)[0]
    secs = []
    so = opt + optsz
    for i in range(nsec):
        o = so + 40 * i
        vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", data, o + 8)
        secs.append((vaddr, vsize, rawptr, rawsize))

    def off(rva):
        for vaddr, vsize, rawptr, rawsize in secs:
            if vaddr <= rva < vaddr + max(vsize, rawsize):
                return rawptr + (rva - vaddr)
        return None

    eo = off(exp_rva)
    nfun, nnam = struct.unpack_from("<II", data, eo + 20)
    a_rva, n_rva, o_rva = struct.unpack_from("<III", data, eo + 28)
    ao, no, oo = off(a_rva), off(n_rva), off(o_rva)
    funcs = {}
    for i in range(nnam):
        nr = struct.unpack_from("<I", data, no + 4 * i)[0]
        p = off(nr)
        end = data.index(b"\0", p)
        name = data[p:end].decode("ascii", "replace")
        ordi = struct.unpack_from("<H", data, oo + 2 * i)[0]
        funcs[name] = struct.unpack_from("<I", data, ao + 4 * ordi)[0]
    return data, funcs, off


def main(argv):
    path = argv[1] if len(argv) > 1 else r"C:\Windows\System32\ws2_32.dll"
    names = argv[2:] or ["recv", "WSARecv", "recvfrom", "WSARecvFrom"]
    data, funcs, off = load_pe(path)
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = False
    print("=== %s ===" % path)
    for nm in names:
        rva = funcs.get(nm)
        if rva is None:
            print("%-12s : 导出不存在 / 是数据导出" % nm)
            continue
        o = off(rva)
        code = data[o:o + 80]
        print("--- %s  rva=0x%X  file=0x%X ---" % (nm, rva, o))
        cum = 0
        for ins in md.disasm(code, rva):
            print("  +%02d  0x%X  %-20s %s %s"
                  % (cum, ins.address, ins.bytes.hex(), ins.mnemonic, ins.op_str))
            cum += ins.size
            if cum >= 40:
                break
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
