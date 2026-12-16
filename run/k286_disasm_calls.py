"""k286_disasm_calls.py — 反汇编某方法区间，打印每条 call 的目标方法名（IDB 坏时的替代）。

用法：py-run workspace:azupro/raw/azupro/run/k286_disasm_calls.py <GameAssembly.dll> <startRVA_hex> <size_hex>
判据：输出指令地址 + 文本 + call 目标名（script.json 映射）；无 capstone 时明示不可用。
"""
import json
import os
import struct
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RUN = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.abspath(os.path.join(RUN, "..", "raw", "external", "il2cppdumper", "script.json"))


def pe_sections(path):
    with open(path, "rb") as f:
        f.seek(0x3C)
        e_lfanew = struct.unpack("<I", f.read(4))[0]
        f.seek(e_lfanew)
        if f.read(4) != b"PE\0\0":
            raise SystemExit("not PE")
        f.read(2)
        nsec = struct.unpack("<H", f.read(2))[0]
        f.read(12)
        opt_size = struct.unpack("<H", f.read(2))[0]
        f.read(2)
        opt = f.read(opt_size)
        base = struct.unpack("<Q", opt[24:32])[0] if len(opt) >= 32 else 0
        secs = []
        for _ in range(nsec):
            raw = f.read(40)
            name = raw[:8].rstrip(b"\0").decode("latin1")
            vsize, va, rawsize, rawoff = struct.unpack("<IIII", raw[8:24])
            secs.append({"name": name, "va": va, "vsize": vsize, "rawsize": rawsize, "rawoff": rawoff})
    return base, secs


def main(argv):
    if len(argv) < 4:
        print("usage: k286_disasm_calls.py <dll> <startRVA_hex> <size_hex>")
        return 2
    try:
        from capstone import Cs, CS_ARCH_X86, CS_MODE_64
    except Exception as e:  # noqa: BLE001
        print("NO_CAPSTONE %s" % e)
        return 3
    dll, start, size = argv[1], int(argv[2], 16), int(argv[3], 16)
    base, secs = pe_sections(dll)
    sec = None
    for s in secs:
        if s["va"] <= start < s["va"] + max(s["vsize"], s["rawsize"]):
            sec = s
            break
    if not sec:
        print("RVA_NOT_IN_SECTION")
        return 1
    off = sec["rawoff"] + (start - sec["va"])
    with open(dll, "rb") as f:
        f.seek(off)
        buf = f.read(size)

    sm = json.load(open(SCRIPT, encoding="utf-8"))["ScriptMethod"]
    by_addr = {}
    for m in sm:
        by_addr.setdefault(m["Address"], m["Name"])

    md = Cs(CS_ARCH_X86, CS_MODE_64)
    md.detail = True
    calls_only = "--calls-only" in argv
    for ins in md.disasm(buf, start):
        text = "%s %s" % (ins.mnemonic, ins.op_str)
        extra = ""
        if ins.mnemonic.startswith("call"):
            tgt = None
            if ins.operands and ins.operands[0].type == 2:  # imm
                tgt = ins.operands[0].imm
            if tgt:
                extra = "   -> %s" % by_addr.get(tgt, "sub_%X" % tgt)
        if calls_only and not extra:
            continue
        print("0x%X  %-46s%s" % (ins.address, text, extra))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
