# -*- coding: utf-8 -*-
"""只读：扫描 metadata 中“高可打印 + 高 NUL 密度”区域，找 string table 起点候选。"""
import sys

P = r"D:\Mau\WorkSpace\azupro\raw\azupro\dump\region_7C400000.bin"
data = open(P, "rb").read()
WIN = 4096
best = []
start = 0x1000
end = len(data) - WIN
step = 0x10000
i = start
while i < end:
    chunk = data[i:i + WIN]
    printable = sum(1 for b in chunk if 0x20 <= b <= 0x7E)
    nul = chunk.count(0)
    if printable / WIN > 0.85 and nul / WIN > 0.03:
        best.append((i, printable, nul))
        i += step
    else:
        i += 0x1000
for off, p, n in best[:40]:
    print("0x%X printable=%.2f nul=%.2f" % (off, p / WIN, n / WIN))
print("candidates", len(best))
