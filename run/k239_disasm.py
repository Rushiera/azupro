"""反汇编指定 RVA 的小段（#167 取证：SimpleMemoryStream.ReadString / VStringWR.Read）。

用法：py-run k239_disasm.py 0x67E9D90 0x67F8AC0 [--n 96] [--dll <path>]
"""
import sys

DLL = r'D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\GameAssembly.dll'


def main():
    args = sys.argv[1:]
    n = 96
    if '--n' in args:
        n = int(args[args.index('--n') + 1])
    dll = DLL
    if '--dll' in args:
        dll = args[args.index('--dll') + 1]
    rvas = []
    for a in args:
        if not a.startswith('0x'):
            continue
        v = int(a, 16)
        rvas.append(v)
    if not rvas:
        print('usage: k239_disasm.py 0x<VA_or_RVA> ...')
        return 2

    import pefile
    import capstone

    pe = pefile.PE(dll, fast_load=True)
    imgbase = pe.OPTIONAL_HEADER.ImageBase
    rvas = [v - imgbase if v >= imgbase else v for v in rvas]
    secs = [(s.VirtualAddress, s.VirtualAddress + max(s.Misc_VirtualSize, s.SizeOfRawData),
             s.PointerToRawData, s.SizeOfRawData) for s in pe.sections]

    def rva2off(rva):
        for va, vend, raw, rsize in secs:
            if va <= rva < vend:
                return raw + (rva - va)
        return None

    with open(dll, 'rb') as f:
        blob = f.read()

    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = False
    for rva in rvas:
        off = rva2off(rva)
        print('=== RVA 0x%X -> file 0x%X (VA 0x%X)' % (rva, off or 0, imgbase + rva))
        if off is None:
            print('  NOT_IN_SECTION')
            continue
        code = blob[off:off + n]
        for ins in md.disasm(code, imgbase + rva):
            print('  %s %-28s %s' % (ins.address.__format__('x').rjust(12, '0'), ins.mnemonic, ins.op_str))
    return 0


if __name__ == '__main__':
    sys.exit(main())
