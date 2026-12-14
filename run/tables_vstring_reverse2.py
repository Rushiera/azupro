# -*- coding: utf-8 -*-
import struct, sys, os
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from k178_vstring import VStr
import time

v = VStr()
N = v.strings_count
t0 = time.time()
offs = struct.unpack("<%dI" % N, v.dec(v.OFF_TABLE_FILE - 4120, N * 4))
print("decoded", len(offs), "%.1fs" % (time.time() - t0))
# find entries near needle content 119240999 (+/- 4120)
target = 119240999
near = [(i, o) for i, o in enumerate(offs) if target - 4120 <= o <= target + 4120]
print("entries with offset in [target-4120, target+4120]:", near[:20], "count", len(near))
# look at what strings those entries point to
for i, o in near[:10]:
    st, off, s = v.get(i)
    print("  key", i, "off", o, st, repr(s)[:80])
# also check exact value presence for content pos forms
for val in (119240999, 119240995, 119245119, 119245123):
    idx = [i for i, o in enumerate(offs) if o == val]
    print("value", val, "->", idx[:5], len(idx))
