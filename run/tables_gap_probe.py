# -*- coding: utf-8 -*-
import sys, struct
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, r"D:\Mau\WorkSpace\azupro\raw\azupro\run")
import tables_selfscan as S
dec = open(S.DEC, "rb").read()
start = 19367520
gap = dec[start:]
print("gap len", len(gap), "LRGB count", gap.count(b"LRGB"))
for needle in [b"4337921263927808", b"4337921263928064", b"1001"]:
    print(needle, gap.count(needle))
# sequence of table starts inside gap: look for patterns [4B LE total]['LRGB']['1001']
pos = 0; hits = []
while True:
    i = gap.find(b"LRGB", pos)
    if i < 0: break
    if gap[i+4:i+8] == b"1001":
        hits.append(i)
    pos = i + 1
print("LRGB+1001 hits:", len(hits), hits[:10])
if hits:
    for h in hits[:3]:
        s = start + h - 4
        print(" at", s, "total", struct.unpack_from("<I", dec, s)[0], "hex", dec[s:s+120].hex()[:200])
# what about 2264-like index at gap start?
for i in range(0, 64):
    pass
print("gap head hex:", gap[:128].hex())
