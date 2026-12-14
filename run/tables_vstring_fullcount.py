# -*- coding: utf-8 -*-
import sys, os, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from k178_vstring import VStr
v = VStr()
needles = ["迅岚", "启程行箧", "狼嚎平原入口", "燎锋", "破势"]
nb = [n.encode("utf-8") for n in needles]
counts = [0] * len(nb)
first = {}
CL = 2 << 20
pos = 0
t0 = time.time()
while pos < v.content_len:
    n = min(CL, v.content_len - pos)
    buf = v.dec(pos, n)
    for i, b in enumerate(nb):
        j = buf.find(b)
        while j >= 0:
            counts[i] += 1
            if i not in first: first[i] = pos + j
            j = buf.find(b, j + 1)
    pos += n
print("scan %.1fs" % (time.time() - t0))
for i, s in enumerate(needles):
    print("  %r count=%d first=%s" % (s, counts[i], first.get(i)))
