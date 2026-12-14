# -*- coding: utf-8 -*-
import struct, sys, os, bisect
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tables_selfscan as S

dec = open(S.DEC, "rb").read()
entries = json.load(open(S.IDX, encoding="utf-8"))["entries"] if False else None
import json
entries = json.load(open(S.IDX, encoding="utf-8"))["entries"]
starts = sorted([(off - 4120, name) for name, off in entries])
sv = [s for s, _ in starts]

def locate(cpos):
    i = bisect.bisect_right(sv, cpos) - 1
    if i < 0: return None
    s, name = starts[i]
    total = struct.unpack_from("<I", dec, s)[0]
    return (name, cpos - s, total)

for val in [433804581798144, 38654705664256, 4337921263927808, 42953967927552]:
    le8 = struct.pack("<Q", val)
    hits = []
    p = dec.find(le8)
    while p >= 0 and len(hits) < 30:
        hits.append(p); p = dec.find(le8, p + 1)
    locs = {}
    for h in hits:
        l = locate(h)
        locs.setdefault(l[0] if l else "?", []).append((l[1] if l else -1, l[2] if l else -1))
    print(val, "hits", len(hits), "->", {k: v[:3] for k, v in locs.items()})
