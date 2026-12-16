# -*- coding: utf-8 -*-
"""k188_find_calls.py — 扫 PE 可执行段里的 E8 rel32 调用点，匹配给定目标 RVA 列表。

用法:
  py-run workspace:azupro/raw/azupro/run/k188_find_calls.py <dll> <rva> [<rva> ...]

输出:
  exec_bytes / e8_cands / 每目标命中数 + 调用点 RVA
判据:
  - 只扫 IMAGE_SCN_MEM_EXECUTE 段; rel32 目标 = caller_rva + 5 + rel32
  - 纯 stdlib（bytes.find），无 numpy 依赖
"""
import sys
import struct

import pefile


def main():
    if len(sys.argv) < 3:
        print("usage: k188_find_calls.py <dll> <rva> [<rva> ...]")
        return 2
    dll = sys.argv[1]
    targets = {int(x, 16) for x in sys.argv[2:]}
    pe = pefile.PE(dll, fast_load=True)
    image_base = pe.OPTIONAL_HEADER.ImageBase
    data = open(dll, "rb").read()
    total_bytes = 0
    total_cands = 0
    hits = {t: [] for t in targets}
    for sec in pe.sections:
        if not (sec.Characteristics & 0x20000000):  # IMAGE_SCN_MEM_EXECUTE
            continue
        start = sec.PointerToRawData
        size = sec.SizeOfRawData
        if size <= 0:
            continue
        total_bytes += size
        sec_rva = sec.VirtualAddress
        end = start + size - 5
        pos = start
        while True:
            pos = data.find(b"\xE8", pos, start + size)
            if pos < 0 or pos > end:
                break
            total_cands += 1
            rva = sec_rva + (pos - start)
            rel32 = struct.unpack_from("<i", data, pos + 1)[0]
            tgt = rva + 5 + rel32
            if tgt in hits:
                hits[tgt].append(rva)
            pos += 1
    print("image_base=0x%X exec_bytes=%d e8_cands=%d" % (image_base, total_bytes, total_cands))
    for t in sorted(targets):
        hs = hits[t]
        print("TARGET 0x%X -> %d" % (t, len(hs)))
        for c in hs:
            print("  0x%X" % c)
    return 0


if __name__ == "__main__":
    sys.exit(main())
