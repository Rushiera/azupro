# -*- coding: utf-8 -*-
"""扫 PE 里所有 `lea reg, [rip+disp32]`（REX.W 48 8D /r），找目标等于给定 RVA 的指令。

用法：py-run find_lea.py <dll> <target_rva_hex> [more...]
判据：命中 = 该字符串/全局被哪条指令引用；RVA 减去所在函数起点（pdata_lookup）即调用者。
"""
import re
import struct
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

SEG_HINT = [
    (".text", 0x1000, 0x400, 0),          # rawsize 由 PE 头读，这里只做兜底
]


def load(path):
    data = open(path, "rb").read()
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    nsec = struct.unpack_from("<H", data, pe + 6)[0]
    optsz = struct.unpack_from("<H", data, pe + 20)[0]
    opt = pe + 24
    magic = struct.unpack_from("<H", data, opt)[0]
    ib = struct.unpack_from("<Q", data, opt + 24)[0] if magic == 0x20B else struct.unpack_from("<I", data, opt + 28)[0]
    so = opt + optsz
    secs = []
    for i in range(nsec):
        o = so + 40 * i
        name = data[o:o + 8].rstrip(b"\0").decode("ascii", "replace")
        vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", data, o + 8)
        secs.append((name, vaddr, vsize, rawptr, rawsize))
    return data, secs, ib


def main():
    path = sys.argv[1]
    targets = {int(x, 16) for x in sys.argv[2:]}
    data, secs, ib = load(path)
    print("file=%s imagebase=%#x targets=%s" % (path, len(data), [hex(t) for t in sorted(targets)]))
    for name, vaddr, vsize, rawptr, rawsize in secs:
        if name not in (".text", "il2cpp"):
            continue
        chunk = data[rawptr:rawptr + rawsize]
        hits = []
        # 48 8D /r 形式：REX.W + 8D + modrm(rip) + disp32
        for m in re.finditer(b"\x48\x8d", chunk):
            j = m.start()
            if j + 7 > len(chunk):
                break
            modrm = chunk[j + 2]
            if (modrm & 0xC7) != 0x05:      # mod=00 rm=101 → rip 相对
                continue
            disp = struct.unpack_from("<i", chunk, j + 3)[0]
            va = vaddr + j
            tgt = va + 7 + disp
            if tgt in targets:
                hits.append((hex(va), hex(tgt), hex(modrm)))
        print("SEG %-8s hits=%d" % (name, len(hits)))
        for h in hits[:30]:
            print("  lea@rva=%s -> %s (modrm=%s)" % h)
        if len(hits) > 30:
            print("  ... total", len(hits))


main()
