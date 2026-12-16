# -*- coding: utf-8 -*-
import struct, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, r"D:\Mau\WorkSpace\azupro\raw\azupro\run")
import tables_selfscan as S
dec = open(S.DEC, "rb").read()
pos = 0; recs = []
while True:
    i = dec.find(b"LRGB", pos)
    if i < 0: break
    if dec[i+4:i+8] == b"1001" and i >= 4:
        t = S.Table(dec, i - 4 + 4120, "x")
        if t.cols == 2 and t.types == ["int64", "string"] and t.names == ["id", "value"]:
            recs.append(t)
    pos = i + 1
target = 433804581798144
tot = 0; hits = []
for ti, t in enumerate(recs):
    for r in range(t.rows):
        rb = t.row_base + r * t.row_width
        tid = struct.unpack_from("<Q", dec, rb + t.offs[0])[0]
        tot += 1
        if tid == target or abs(tid - target) < 100000:
            hits.append((ti, r, tid))
print("total rows", tot, "hits", hits[:10])
# look at the largest lang table ids range
maxid = 0; minid = 1 << 63
for t in recs:
    for r in range(t.rows):
        rb = t.row_base + r * t.row_width
        tid = struct.unpack_from("<Q", dec, rb + t.offs[0])[0]
        maxid = max(maxid, tid); minid = min(minid, tid)
print("id range", minid, maxid)
