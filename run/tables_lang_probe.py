# -*- coding: utf-8 -*-
import struct, sys, json
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, r"D:\Mau\WorkSpace\azupro\raw\azupro\run")
import tables_selfscan as S
dec = open(S.DEC, "rb").read()
start = 19367520
pos = 0; hits = []
while True:
    i = dec.find(b"LRGB", start + pos)
    if i < 0: break
    if dec[i+4:i+8] == b"1001":
        hits.append(i - 4)
    pos = i - start + 1
print("lang tables:", len(hits))
for h in hits[:3]:
    t = S.Table(dec, h + 4120, "lang?")
    print("== at", h, "cols", t.cols, "rows", t.rows, "rowWidth", t.row_width, "ok", t.ok)
    print("   types:", t.types)
    print("   names:", t.names)
    # print first 2 rows raw values
    for r in range(min(2, t.rows)):
        rb = t.row_base + r * t.row_width
        vals = []
        for c in range(t.cols):
            w = S.COL_W.get(t.types[c], 4)
            off = t.offs[c]
            v = struct.unpack_from("<Q" if w == 8 else "<I", dec, rb + off)[0]
            vals.append((t.types[c], v))
        print("   row", r, vals[:6])
