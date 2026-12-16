# -*- coding: utf-8 -*-
import json, struct, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, r"D:\Mau\WorkSpace\azupro\raw\azupro\run")
import tables_selfscan as S
dec = open(S.DEC, "rb").read()
entries = json.load(open(S.IDX, encoding="utf-8"))["entries"]
starts = sorted((off - 4120, name) for name, off in entries)
maxend = 0; who = None
for i, (s, name) in enumerate(starts):
    total = struct.unpack_from("<I", dec, s)[0]
    e = s + total
    if e > maxend: maxend, who = e, name
print("content len", len(dec), "maxend", maxend, "who", who, "gap", len(dec) - maxend)
print("first start", starts[0], "count", len(starts))
# check gaps between table records
gaps = []
for i in range(1, len(starts)):
    prev_s = starts[i-1][0]; prev_total = struct.unpack_from("<I", dec, prev_s)[0]
    if starts[i][0] != prev_s + prev_total:
        gaps.append((starts[i-1][1], starts[i][0] - (prev_s + prev_total)))
print("non-contiguous gaps:", len(gaps), gaps[:10])
# what's after maxend?
print("tail hex:", dec[maxend:maxend+64].hex() if maxend < len(dec) else None)
print("head of content:", dec[:64].hex())
