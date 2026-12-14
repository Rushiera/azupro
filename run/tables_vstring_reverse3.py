# -*- coding: utf-8 -*-
import struct, sys, os
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from k178_vstring import VStr
v = VStr()
N = v.strings_count
offs = struct.unpack("<%dI" % N, v.dec(v.OFF_TABLE_FILE - 4120, N * 4))
target = 119240999
lo = 0; hi = N - 1
# offs may be sorted by value; check monotonic near
import bisect
# find bounding entries
found = None
for i in range(0, N):
    pass
# use bisect if sorted (test)
sorted_ok = all(offs[i] <= offs[i+1] for i in range(0, min(N-1, 100000)))
print("sorted sample ok:", sorted_ok)
i = bisect.bisect_right(offs, target)
print("bisect idx:", i)
for j in range(max(0, i-3), min(N, i+3)):
    st, off, s = v.get(j)
    print("  key", j, "off", offs[j], st, repr(s)[:120])
