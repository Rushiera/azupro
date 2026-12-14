# -*- coding: utf-8 -*-
import struct, sys, os, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from k178_vstring import VStr

v = VStr()
needles = ["迅岚", "寒悠悠", "启程行箧", "狼嚎平原入口", "燎锋"]
nb = [n.encode("utf-8") for n in needles]
CL = 2 << 20
pos = 0
hits = []
t0 = time.time()
while pos < v.content_len:
    n = min(CL, v.content_len - pos)
    buf = v.dec(pos, n)
    for i, b in enumerate(nb):
        j = buf.find(b)
        while j >= 0:
            hits.append((needles[i], pos + j))
            j = buf.find(b, j + 1)
    pos += n
print("scan %.1fs hits=%d" % (time.time() - t0, len(hits)))
for h in hits[:20]: print("  ", h)
if hits:
    N = v.strings_count
    offs = struct.unpack("<%dI" % N, v.dec(v.OFF_TABLE_FILE - 4120, N * 4))
    rev = {}
    for i, o in enumerate(offs): rev.setdefault(o, i)
    for txt, cpos in hits[:10]:
        k = rev.get(cpos - 4 + 4120)
        print("   %r content=%d key_at_prefix=%s" % (txt, cpos, k))
