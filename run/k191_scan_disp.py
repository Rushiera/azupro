# -*- coding: utf-8 -*-
"""k191_scan_disp.py — 扫 PE 可执行段里「访问 [reg + disp32]」的指令（disp32 反查 + capstone 定案）。

为什么需要：`set_playerMouseLock` 是 private 小 setter，`E8` 扫 0 命中（内联 / 经 `[obj+off]` 直写）。
要回答「谁把 playerMouseLock 置 true」，只能找**直接访问 `[obj+0x470]` 的指令**。

做法（不做全库线性反汇编——225 MB 太贵）：
  1) 按 `disp32` 小端序列扫候选（如 0x470 → `70 04 00 00`）；
  2) 对每个候选，回看 1–8 字节逐起点用 capstone 解**一条**指令；
  3) 命中判据 = 指令区间覆盖 disp32 末尾 + 操作数文本含该 disp 值。

用法:
  proc-run workspace:tools/bench/python/python.exe k191_scan_disp.py <dll> 0x470 [0x1C0 ...]
输出:
  每偏移：候选数 / 命中数；逐条 RVA + 指令文本 + 粗分类（写 / 读）
"""
import struct
import sys

import capstone
import pefile

md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
md.detail = False


def confirm(data, file_pos, disp, sec_start):
    """回看 1..8 字节逐起点解一条指令，返回能覆盖 disp32 末尾且操作数含 disp 的（去重）列表。"""
    out = []
    seen = set()
    for back in range(1, 9):
        st = file_pos - back
        if st < sec_start:
            continue
        try:
            insns = list(md.disasm(data[st:st + 16], st, count=1))
        except Exception:
            continue
        if not insns:
            continue
        ins = insns[0]
        if st + ins.size < file_pos + 4:
            continue
        txt = "%s %s" % (ins.mnemonic, ins.op_str)
        if ("0x%x" % disp) not in ins.op_str:
            continue
        key = (ins.bytes.hex(), txt)
        if key in seen:
            continue
        seen.add(key)
        out.append({"text": txt, "bytes": ins.bytes.hex(), "len": ins.size})
    return out


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    dll = sys.argv[1]
    disps = [int(x, 16) for x in sys.argv[2:]]
    pe = pefile.PE(dll, fast_load=True)
    data = open(dll, "rb").read()
    total = 0
    for sec in pe.sections:
        if not (sec.Characteristics & 0x20000000):
            continue
        start = sec.PointerToRawData
        size = sec.SizeOfRawData
        if size <= 0:
            continue
        total += size
        sec_rva = sec.VirtualAddress
        print("=== %s  exec=%d  rva=0x%X file=0x%X ==="
              % (sec.Name.rstrip(b"\0").decode("ascii", "replace"), size, sec_rva, start))
        for disp in disps:
            dle = struct.pack("<I", disp)
            cands = []
            pos = start
            while True:
                pos = data.find(dle, pos, start + size)
                if pos < 0:
                    break
                cands.append(pos)
                pos += 1
            hits = []
            for fp in cands:
                for h in confirm(data, fp, disp, start):
                    hits.append((sec_rva + (fp - start), h))
            print("--- disp=0x%X  candidates=%d  confirmed=%d ---" % (disp, len(cands), len(hits)))
            for rva, h in hits:
                w = "WRITE" if h["text"].split(" ")[0].startswith(("mov", "movzx")) and \
                    not h["text"].startswith(("mov ", "movzx")) else "?"
                # 粗分类：mov/movzx 的第一个操作数是内存 → 读；第二个是内存 → 写
                op = h["text"]
                first_mem = op.split(" ", 1)[1].split(",")[0].strip().startswith(("byte", "word", "dword", "qword", "["))
                kind = "WRITE" if (h["text"].startswith(("mov", "movzx")) and not first_mem) else "read "
                if h["text"].startswith(("test", "cmp")):
                    kind = "read "
                print("  0x%X  %-4s %-28s %s" % (rva, kind, op, h["bytes"]))
    print("exec_bytes=%d" % total)
    return 0


if __name__ == "__main__":
    sys.exit(main())
