# -*- coding: utf-8 -*-
import struct, sys, os
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from k178_vstring import VStr
import time

v = VStr()
t0 = time.time()
N = v.strings_count  # 1631807
off_bytes = v.dec(v.OFF_TABLE_FILE - 4120, N * 4)
offs = struct.unpack("<%dI" % N, off_bytes)
print("decoded offset table: %d entries in %.1fs" % (len(offs), time.time() - t0))
rev = {}
for i, o in enumerate(offs):
    rev.setdefault(o, []).append(i)
print("distinct offsets:", len(rev))

buf = v.dec(119240000, 2000)
needle = b"-107.1|203.231|-852.57|0|3185.036|0"
i = buf.find(needle)
print("needle content pos:", 119240000 + i, "file off:", 119240000 + i + 4120)
# length prefix sits 4 bytes before
ln = struct.unpack_from("<I", v.dec(119240000 + i - 4, 4))[0]
print("len prefix:", ln, "len(needle):", len(needle))
key = rev.get(119240000 + i + 4120)
print("key(s) pointing to needle:", key)
if key:
    for k in key[:5]:
        print("  verify:", v.get(k)[:2], v.get(k)[2][:60])
# also probe: what keys point near 119240999? show a few keys around
for k in [k for k in key[:1]] if key else []:
    pass
