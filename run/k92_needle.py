# -*- coding: utf-8 -*-
"""k92：在二进制里按字节搜特征串（找 UnityCN / key setter 的实现落点）。

用法：python k92_needle.py <file> <needle1> [needle2 ...]
输出：每串命中次数 + 前 8 处偏移（hex）。
"""
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

path = sys.argv[1]
needles = []
for n in sys.argv[2:]:
    if n.startswith("hex:"):
        needles.append((n, bytes.fromhex(n[4:])))
    else:
        needles.append((n, n.encode("utf-8")))

with open(path, "rb") as fh:
    data = fh.read()

print("file =", path, "size =", len(data))
for label, n in needles:
    offs = []
    start = 0
    while True:
        i = data.find(n, start)
        if i < 0:
            break
        offs.append(i)
        start = i + 1
        if len(offs) >= 8:
            break
    print("%-40s hits=%d  first=%s" % (label, len(offs), [hex(o) for o in offs[:8]]))
