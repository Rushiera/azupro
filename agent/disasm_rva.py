# -*- coding: utf-8 -*-
"""按 RVA 反汇编函数头部 —— 给 inline_hook 的 copy_len 提供「指令边界 + RIP 相对」依据。

为什么存在：`inline_hook(target, hook, copy_len)` 把目标函数前 copy_len 字节整段抄到
trampoline 再跳回（`agent/dwmapi_ui_rva.rs::inline_hook`）：
  ① copy_len 切在指令中间 → trampoline 里是半条指令 → 一调即 AV（v8 实测 0xC0000005）；
  ② 被抄进去的指令若是 **RIP 相对**（`lea/mov rax,[rip+xxx]`），抄到新地址后引用会指错。
     → 这种函数不能直接 inline_hook，要么改 hook 点，要么做重定位。

用法:
  py-run workspace:azupro/raw/azupro/agent/disasm_rva.py <dll> <rva-hex> [rva-hex ...] [--bytes 48]
判据: 输出的每个 cum 都是可选 copy_len；带 `RIP` 标的那一行若落在候选前缀里，该前缀不能用。
"""
import struct
import sys

try:
    import capstone
except Exception:
    print("ERR|NO_CAPSTONE|需要 capstone（tools/bench/python 已装）")
    sys.exit(2)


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


def main(argv):
    if len(argv) < 3:
        print("usage: disasm_rva.py <dll> <rva> [rva ...] [--bytes N]")
        return 2
    nbytes = 48
    args = []
    skip = False
    for a in argv[1:]:
        if skip:
            nbytes = int(a, 0)
            skip = False
        elif a == "--bytes":
            skip = True
        else:
            args.append(a)
    path = args[0]
    rvas = [int(x, 16) for x in args[1:]]
    data, secs, ib = load_sections(path)
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = False
    print("=== %s  imagebase=0x%X ===" % (path, ib))
    for rva in rvas:
        o, sec = off_of(secs, rva)
        if o is None:
            print("--- rva=0x%X  [not_loaded] ---" % rva)
            continue
        code = data[o:o + nbytes]
        print("--- rva=0x%X  file=0x%X  sec=%s ---" % (rva, o, sec))
        cum = 0
        for ins in md.disasm(code, rva):
            rip = "  <== RIP" if "rip" in ins.op_str else ""
            print("  +%02d  0x%X  %-24s %s %s%s"
                  % (cum, ins.address, ins.bytes.hex(), ins.mnemonic, ins.op_str, rip))
            cum += ins.size
            if cum >= nbytes - 8:
                break
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
