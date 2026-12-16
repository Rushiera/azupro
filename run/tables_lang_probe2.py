# -*- coding: utf-8 -*-
import struct, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, r"D:\Mau\WorkSpace\azupro\raw\azupro\run")
import tables_selfscan as S
from k178_vstring import VStr
dec = open(S.DEC, "rb").read(); v = VStr()
pos = 0; recs = []
while True:
    i = dec.find(b"LRGB", pos)
    if i < 0: break
    if dec[i+4:i+8] == b"1001" and i >= 4:
        t = S.Table(dec, i - 4 + 4120, "x")
        if t.cols == 2 and t.types == ["int64", "string"] and t.names == ["id", "value"]:
            recs.append(t)
    pos = i + 1
for ti in (1, 23):
    t = recs[ti]
    print("== lang table", ti, "rows", t.rows)
    for r in range(min(3, t.rows)):
        rb = t.row_base + r * t.row_width
        tid = struct.unpack_from("<Q", dec, rb + t.offs[0])[0]
        key = struct.unpack_from("<I", dec, rb + t.offs[1])[0]
        st, off, s = v.get(key + 1024)
        print("   row", r, tid, key, st, repr((s or '')[:40]))
    # find the target row in this table
    for r in range(t.rows):
        rb = t.row_base + r * t.row_width
        tid = struct.unpack_from("<Q", dec, rb + t.offs[0])[0]
        if tid == 433804581798144:
            key = struct.unpack_from("<I", dec, rb + t.offs[1])[0]
            st, off, s = v.get(key + 1024)
            print("   TARGET row", r, "key", key, st, repr(s))
