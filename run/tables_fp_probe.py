# -*- coding: utf-8 -*-
import struct, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, r"D:\Mau\WorkSpace\azupro\raw\azupro\run")
import tables_selfscan as S

dec = open(S.DEC, "rb").read()
entries = dict(__import__("json").load(open(S.IDX, encoding="utf-8"))["entries"])

def segs(off, name):
    s = off - 4120
    fp, cm, ty, nm = S.be32(dec, s+20), S.be32(dec, s+24), S.be32(dec, s+28), S.be32(dec, s+32)
    base = s + 40
    fp_b = dec[base:base+fp]
    return name, fp_b[:80].hex(), fp_b[:80]

for n in ["abbys_buff", "world_borthpos", "hero", "common_item"]:
    print("CORE", segs(entries[n], n))

pos = 0; recs = []
while True:
    i = dec.find(b"LRGB", pos)
    if i < 0: break
    if dec[i+4:i+8] == b"1001" and i >= 4:
        t = S.Table(dec, i - 4 + 4120, "x")
        if t.cols == 2 and t.types == ["int64", "string"] and t.names == ["id", "value"]:
            recs.append(i - 4 + 4120)
    pos = i + 1
for i in range(6):
    print("LANG", i, segs(recs[i], "lang%d" % i))
print("lang fp sample:", [segs(recs[i], "l")[1] for i in range(0, 6)])
