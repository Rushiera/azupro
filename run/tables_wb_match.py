# -*- coding: utf-8 -*-
import struct, sys, json, re
from collections import defaultdict
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, r"D:\Mau\WorkSpace\azupro\raw\azupro\run")
import tables_selfscan as S
from k178_vstring import VStr
dec = open(S.DEC, "rb").read(); v = VStr()
entries = dict(json.load(open(S.IDX, encoding="utf-8"))["entries"])
num = re.compile(r"^\d{6,}$")

def core_ids(name):
    t = S.Table(dec, entries[name], name)
    ids = set()
    sc = [c for c in range(t.cols) if t.types[c] == "string"]
    for r in range(t.rows):
        rb = t.row_base + r * t.row_width
        for c in sc:
            k = struct.unpack_from("<I", dec, rb + t.offs[c])[0]
            st, _, s = v.get(k + 1024)
            if st == "OK" and num.match(s):
                ids.add(int(s))
    return ids

ids = core_ids("world_borthpos")
print("world_borthpos numeric ids:", len(ids))

pos = 0; recs = []
while True:
    i = dec.find(b"LRGB", pos)
    if i < 0: break
    if dec[i+4:i+8] == b"1001" and i >= 4:
        t = S.Table(dec, i - 4 + 4120, "x")
        if t.cols == 2 and t.types == ["int64", "string"] and t.names == ["id", "value"]:
            recs.append(t)
    pos = i + 1

best = []
for li, t in enumerate(recs):
    c = 0; hit_text = None
    for r in range(t.rows):
        rb = t.row_base + r * t.row_width
        tid = struct.unpack_from("<Q", dec, rb + t.offs[0])[0]
        if tid in ids:
            c += 1
            if tid == 42953967927552 and hit_text is None:
                key = struct.unpack_from("<I", dec, rb + t.offs[1])[0]
                st, _, s = v.get(key + 1024)
                hit_text = s
    if c: best.append((c, li, t.rows, hit_text))
best.sort(reverse=True)
for b in best[:8]: print(b)
