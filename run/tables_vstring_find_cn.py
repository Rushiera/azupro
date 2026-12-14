# -*- coding: utf-8 -*-
import struct, sys, os
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from k178_vstring import VStr

try:
    import numpy as np
    print("numpy available", np.__version__)
except Exception as e:
    print("no numpy:", e); sys.exit(1)

v = VStr()
keys = np.frombuffer(v.keys, dtype=np.uint8).astype(np.int64)
needles = ["迅岚", "启程行箧·轻装", "狼嚎平原入口", "寒悠悠"]
nb = [n.encode("utf-8") for n in needles]
CL = 4 << 20
pos = 0
hits = []
while pos < v.content_len:
    n = min(CL, v.content_len - pos)
    p = np.arange(pos, pos + n, dtype=np.int64)
    mask = keys[(p + keys[(p >> 12) & 0xFF]) & 0xFFF]
    raw = np.frombuffer(v.raw(4120 + pos, n), dtype=np.uint8).astype(np.int64)
    out = (raw ^ mask).astype(np.uint8).tobytes()
    for nb_i, nb_b in enumerate(nb):
        i = out.find(nb_b)
        while i >= 0:
            hits.append((needles[nb_i], pos + i))
            i = out.find(nb_b, i + 1)
    pos += n
print("hits:", hits[:40], "total", len(hits))
# map content pos -> key via offsets table
import time
N = v.strings_count
t0 = time.time()
offs = struct.unpack("<%dI" % N, v.dec(v.OFF_TABLE_FILE - 4120, N * 4))
print("offsets decoded %.1fs" % (time.time() - t0))
rev = {}
for i, o in enumerate(offs):
    rev.setdefault(o, i)
for txt, cpos in hits[:10]:
    # string starts at cpos; length prefix at cpos-4
    off = cpos - 4 + 4120
    k = rev.get(off)
    print("  %r content=%d -> key=%s" % (txt, cpos, k))
