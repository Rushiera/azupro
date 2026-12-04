# -*- coding: utf-8 -*-
"""在 PE 里扫 E8 rel32 直接调用，找「谁 call 目标 RVA」。

用法：py-run find_calls.py <dll> <target_rva_hex> [more_rva_hex ...]
判据：列出每个命中 -> 段名 + 调用点 RVA（调用者所在函数用 IDA 再定位）。
为什么需要它：IDA 库对 IL2CPP 的 icall wrapper（rva 0xd060c60）没有函数定义，
probe_xref 返回 in_func=null / count=0，不能作「无人调用」的证据。
"""
import re
import struct
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# (name, vaddr, rawptr, rawsize) —— probe_pe.py 实测（2026-12-04）
SEGS = [
    (".text", 0x1000, 0x400, 22858240),
    ("il2cpp", 0x15CE000, 0x15CCE00, 202475520),
    (".rdata", 0xD6E7000, 0xD6E5600, 55265792),
    (".data", 0x10B9C000, 0x10B9A000, 12783616),
    (".pdata", 0x11AFA000, 0x117CB000, 12890624),
]


def main():
    path = sys.argv[1]
    targets = {int(x, 16) for x in sys.argv[2:]}
    if not targets:
        print("usage: find_calls.py <dll> <rva...>")
        return
    data = open(path, "rb").read()
    print("file=%s bytes=%d targets=%s" % (path, len(data), [hex(t) for t in sorted(targets)]))
    for name, vaddr, rawptr, rawsize in SEGS:
        chunk = data[rawptr:rawptr + rawsize]
        hits = []
        for m in re.finditer(b"\xe8", chunk):
            j = m.start()
            if j + 5 > len(chunk):
                break
            disp = struct.unpack_from("<i", chunk, j + 1)[0]
            va = vaddr + j
            tgt = va + 5 + disp
            if tgt in targets:
                hits.append((hex(va), hex(tgt)))
        print("SEG %-8s scanned=%d hits=%d" % (name, len(chunk), len(hits)))
        for h in hits[:40]:
            print("  call@rva=%s -> %s" % h)
        if len(hits) > 40:
            print("  ... total", len(hits))


main()
