"""在 PE 的 .text 里用 capstone 扫 RIP-relative 引用，找「谁引用了某个文件偏移/VA」。

用法：python find_xref.py <pe> <target1,target2,...> [mode]
  mode=file（默认）目标按文件偏移给；mode=va 目标按 VA 给。
判据：命中行 = 指令地址(VA) / 目标(VA) / 指令文本。
"""
import struct
import sys

try:
    import capstone
except Exception as e:
    print("NO_CAPSTONE", e)
    sys.exit(2)


def read_pe(path):
    with open(path, "rb") as f:
        d = f.read()
    if d[:2] != b"MZ":
        return None
    e = struct.unpack_from("<I", d, 0x3C)[0]
    coff = e + 4
    nsec = struct.unpack_from("<H", d, coff + 2)[0]
    optsz = struct.unpack_from("<H", d, coff + 16)[0]
    opt = coff + 20
    magic = struct.unpack_from("<H", d, opt)[0]
    plus = magic == 0x20B
    imagebase = struct.unpack_from("<Q", d, opt + 24)[0] if plus else struct.unpack_from("<I", d, opt + 28)[0]
    sects = []
    so = opt + optsz
    for i in range(nsec):
        s = so + i * 40
        name = d[s:s + 8].rstrip(b"\0").decode("latin1")
        vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", d, s + 8)
        sects.append({"name": name, "va": vaddr, "vsz": vsize, "raw": rawptr, "rawsz": rawsize})
    return {"d": d, "imagebase": imagebase, "sects": sects, "plus": plus}


def fileoff_to_va(pe, off):
    for s in pe["sects"]:
        if s["raw"] <= off < s["raw"] + s["rawsz"]:
            return pe["imagebase"] + s["va"] + (off - s["raw"])
    return None


def main():
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:
        pass
    path = sys.argv[1]
    raws = [int(x, 16) for x in sys.argv[2].split(",")]
    mode = sys.argv[3] if len(sys.argv) > 3 else "file"
    pe = read_pe(path)
    if not pe:
        print("BAD_PE")
        return
    if mode == "file":
        targets = []
        for r in raws:
            va = fileoff_to_va(pe, r)
            if va is None:
                print(f"# target {r:#x} not mapped")
                continue
            targets.append(va)
            print(f"# target file={r:#x} va={va:#x}")
    else:
        targets = raws
        for t in targets:
            print(f"# target va={t:#x}")

    ib = pe["imagebase"]
    d = pe["d"]
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    total = 0
    for s in pe["sects"]:
        if s["name"] not in (".text", "CODE"):
            continue
        base_va = ib + s["va"]
        code = d[s["raw"]:s["raw"] + s["rawsz"]]
        print(f"# scanning {s['name']} va={base_va:#x} size={len(code)}")
        for ins in md.disasm(code, base_va):
            total += 1
            try:
                for op in ins.operands:
                    if op.type != capstone.x86.X86_OP_MEM:
                        continue
                    if op.mem.base != capstone.x86.X86_REG_RIP:
                        continue
                    tgt = ins.address + ins.size + op.mem.disp
                    for t in targets:
                        if tgt == t:
                            print(f"{ins.address:#x}\t{ins.mnemonic} {ins.op_str}\t-> {t:#x}")
            except Exception:
                pass
    print(f"scanned_insns={total}")


if __name__ == "__main__":
    main()
