# -*- coding: utf-8 -*-
import struct, sys, json
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, r"D:\Mau\WorkSpace\azupro\raw\azupro\run")
import tables_selfscan as S
from k178_vstring import VStr

dec = open(S.DEC, "rb").read()
v = VStr()
# 找 357 张语言表：LRGB1001 + cols=2 + types=[int64,string] + names=[id,value]
pos = 0
recs = []
while True:
    i = dec.find(b"LRGB", pos)
    if i < 0: break
    if dec[i+4:i+8] == b"1001" and i >= 4:
        t = S.Table(dec, i - 4 + 4120, "x")
        if t.cols == 2 and t.types == ["int64", "string"] and t.names == ["id", "value"]:
            recs.append(t)
    pos = i + 1
print("lang tables found:", len(recs))
LANG = {}
bad = 0
for t in recs:
    for r in range(t.rows):
        rb = t.row_base + r * t.row_width
        tid = struct.unpack_from("<Q", dec, rb + t.offs[0])[0]
        key = struct.unpack_from("<I", dec, rb + t.offs[1])[0]
        st, off, s = v.get(key + 1024)
        if st == "OK":
            LANG[tid] = s
        else:
            bad += 1
print("lang entries:", len(LANG), "bad:", bad)
for tid in [4337921263927808, 42953967927552, 38654705664256, 433804581798144]:
    print("  ", tid, "->", (LANG.get(tid) or "MISS")[:60])
