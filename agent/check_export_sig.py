# -*- coding: utf-8 -*-
"""静态验证：GameAssembly.dll 导出 il2cpp_domain_get_assemblies 的 size 参数宽度。

背景（todo #74 根因假设）：
  agent 里声明 `domain_get_assemblies: extern "system" fn(*mut c_void, *mut u32) -> ...`
  而 IL2CPP 公开头文件是 `size_t* size`（x64 = 8 字节）。
  若真实实现写 8 字节、调用方只给 4 字节栈变量 → 越界写 4 字节，覆盖相邻变量
  （观察到的现象：rva 的 want 打印 0x0、il2cpp 的 domain 打印 0x0）。

用法: py check_export_sig.py <GameAssembly.dll>
判据: 反汇编里出现 `mov [rdx], r??`（8 字节存）→ size 是 8 字节（u32 声明错）；
      出现 `mov [rdx], e??`（4 字节存）→ size 是 4 字节（u32 声明对）。
"""
import struct
import sys

from capstone import Cs, CS_ARCH_X86, CS_MODE_64


def load_pe(path):
    data = open(path, "rb").read()
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe:pe + 4] != b"PE\0\0":
        raise SystemExit("not PE")
    coff = pe + 4
    nsec = struct.unpack_from("<H", data, coff + 2)[0]
    optsz = struct.unpack_from("<H", data, coff + 16)[0]
    opt = coff + 20
    magic = struct.unpack_from("<H", data, opt)[0]
    ddoff = opt + (112 if magic == 0x20B else 96)
    exp_rva, exp_sz = struct.unpack_from("<II", data, ddoff)
    sec = opt + optsz
    sections = []
    for i in range(nsec):
        s = sec + i * 40
        name = data[s:s + 8].rstrip(b"\0").decode("latin1")
        vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", data, s + 8)
        sections.append((name, vaddr, vsize, rawptr, rawsize))
    return data, exp_rva, exp_sz, sections


def rva2off(sections, rva):
    for name, vaddr, vsize, rawptr, rawsize in sections:
        if vaddr <= rva < vaddr + max(vsize, rawsize):
            return rawptr + (rva - vaddr)
    return None


def cstr(data, off):
    end = data.index(b"\0", off)
    return data[off:end].decode("latin1")


def main():
    path = sys.argv[1]
    data, exp_rva, exp_sz, sections = load_pe(path)
    print("sections:", [(n, hex(v), hex(vs), hex(rp), hex(rs)) for n, v, vs, rp, rs in sections])
    off = rva2off(sections, exp_rva)
    nfun, nnam, afun, anam, aord = struct.unpack_from("<IIIII", data, off + 20)
    print("exports:", nfun)
    names_off = rva2off(sections, anam)
    funcs_off = rva2off(sections, afun)
    names = {}
    for i in range(nnam):
        nrva = struct.unpack_from("<I", data, names_off + i * 4)[0]
        noff = rva2off(sections, nrva)
        names[i] = cstr(data, noff)
    md = Cs(CS_ARCH_X86, CS_MODE_64)
    target = "il2cpp_domain_get_assemblies"
    hit = None
    for i in range(nfun):
        if names.get(i) == target:
            frva = struct.unpack_from("<I", data, funcs_off + i * 4)[0]
            hit = frva
            break
    if hit is None:
        print("export not found:", target)
        return
    fo = rva2off(sections, hit)
    print(f"{target} RVA {hit:#x} fileoff {fo:#x}")
    code = data[fo:fo + 160]
    for ins in md.disasm(code, hit):
        print(f"  {ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}")
        if ins.address - hit > 140:
            break


if __name__ == "__main__":
    main()
