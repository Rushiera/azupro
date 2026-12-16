# -*- coding: utf-8 -*-
"""只读：列出指定 ASCII 字符串在 metadata 中的所有出现偏移。"""
import sys

P = r"D:\Mau\WorkSpace\azupro\raw\azupro\dump\region_7C400000.bin"
data = open(P, "rb").read()
for s in sys.argv[1:]:
    b = s.encode("ascii")
    hits = []
    start = 0
    while True:
        i = data.find(b, start)
        if i < 0:
            break
        hits.append(i)
        start = i + 1
    print("%s  hits=%d  %s" % (s, len(hits), [hex(x) for x in hits[:20]]))
