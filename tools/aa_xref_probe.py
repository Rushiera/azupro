"""静态：在 GameAssembly.dll 里找函数调用点与字符串引用（capstone + pefile，只读）。

用法：
  py-run workspace:azupro/raw/azupro/tools/aa_xref_probe.py --needle "vstring"            # 找字符串
  py-run workspace:azupro/raw/azupro/tools/aa_xref_probe.py --rva 0x67F17C0               # 找 call rel32 调用点并打印前文
  py-run workspace:azupro/raw/azupro/tools/aa_xref_probe.py --rva 0x67F17C0 --str "VString/vstring"
判据：调用点 = E8 rel32 命中；前文用 capstone 反汇编，rip 相对 lea 自动解出目标串。
"""
import struct
import sys

import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_64

DLL = r'D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\GameAssembly.dll'

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass


def main():
    args = sys.argv[1:]
    rva = None
    needle = None
    window = 48
    disasm = None
    dlen = 200
    for i, a in enumerate(args):
        if a == '--rva':
            rva = int(args[i + 1], 16)
        elif a == '--needle':
            needle = args[i + 1].encode()
        elif a == '--needle-u16':
            needle = args[i + 1].encode('utf-16-le')
        elif a == '--window':
            window = int(args[i + 1])
        elif a == '--disasm':
            disasm = int(args[i + 1], 16)
        elif a == '--len':
            dlen = int(args[i + 1])
    pe = pefile.PE(DLL, fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    secs = [(s.VirtualAddress, s.Misc_VirtualSize, s.PointerToRawData, s.SizeOfRawData)
            for s in pe.sections]
    data = open(DLL, 'rb').read()
    print('dll=%d bytes imagebase=0x%X sections=%d' % (len(data), base, len(secs)))

    def off2rva(off):
        for va, vsz, praw, rsz in secs:
            if praw <= off < praw + rsz:
                return va + (off - praw)
        return None

    def rva2off(r):
        for va, vsz, praw, rsz in secs:
            if va <= r < va + rsz:
                return praw + (r - va)
        return None

    if needle:
        pos = []
        start = 0
        while True:
            i = data.find(needle, start)
            if i < 0:
                break
            pos.append(i)
            start = i + 1
            if len(pos) >= 20:
                break
        print('needle=%r hits=%d' % (needle, len(pos)))
        for i in pos[:10]:
            r = off2rva(i)
            ctx = data[max(0, i - 32):i + 64]
            print('  off=%d rva=0x%X ctx=%r' % (i, r or 0, ctx[:96]))

    if disasm is not None:
        md = Cs(CS_ARCH_X86, CS_MODE_64)
        fo = rva2off(disasm)
        if fo is None:
            print('ERR|rva2off')
            return 1
        code = data[fo:fo + dlen]
        print('disasm rva=0x%X len=%d' % (disasm, len(code)))
        for ins in md.disasm(code, base + disasm):
            note = ''
            if ins.mnemonic == 'lea' and 'rip' in ins.op_str:
                try:
                    disp = int(ins.op_str.split('rip + ')[1].rstrip(']'), 16)
                    tgt = ins.address + ins.size + disp
                    fo2 = rva2off(tgt - base)
                    if fo2 is not None and 0 <= fo2 < len(data):
                        raw = data[fo2:fo2 + 96].split(b'\x00')[0]
                        if raw and len(raw) >= 3:
                            note = '  ; -> %r' % raw[:72]
                except Exception:
                    pass
            print('  %-10s %-46s%s' % (ins.mnemonic, ins.op_str, note))
        return 0

    if rva is None:
        return 0
    target = base + rva
    md = Cs(CS_ARCH_X86, CS_MODE_64)
    sites = []
    start = 0
    n = len(data)
    while True:
        i = data.find(b'\xe8', start)
        if i < 0 or i + 5 > n:
            break
        rel = struct.unpack_from('<i', data, i + 1)[0]
        o = off2rva(i)
        if o is not None and base + o + 5 + rel == target:
            sites.append(i)
        start = i + 1
    print('call_rva=0x%X sites=%d' % (rva, len(sites)))
    for i in sites[:12]:
        o = off2rva(i)
        print('--- call at rva=0x%X off=%d' % (o, i))
        win_start = max(0, i - window)
        code = data[win_start:i + 5]
        for ins in md.disasm(code, base + (off2rva(win_start) or 0)):
            note = ''
            if ins.mnemonic == 'lea' and 'rip' in ins.op_str:
                try:
                    disp = int(ins.op_str.split('rip + ')[1].rstrip(']'), 16)
                except Exception:
                    disp = None
                if disp is not None:
                    tgt = base + (off2rva(win_start) or 0) + ins.address - (base + (off2rva(win_start) or 0)) + ins.size + disp
                    tgt = ins.address + ins.size + disp
                    fo = rva2off(tgt - base)
                    if fo is not None and 0 <= fo < len(data):
                        raw = data[fo:fo + 64].split(b'\x00')[0]
                        if raw and all(32 <= c < 127 or c >= 0x80 for c in raw[:32]):
                            note = '  ; -> %r' % raw[:56]
            print('    %-8s %s%s' % (ins.mnemonic, ins.op_str, note))
    return 0


if __name__ == '__main__':
    sys.exit(main())
