# -*- coding: utf-8 -*-
import struct, sys, os
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from k178_vstring import VStr
v = VStr()
N = v.strings_count
offs = struct.unpack("<%dI" % N, v.dec(v.OFF_TABLE_FILE - 4120, N * 4))
target_file = 119245115
print("value present:", target_file in set(offs))
# bounding entries by value
near = sorted([(abs(o - target_file), i, o) for i, o in enumerate(offs)])[:6]
for d, i, o in near:
    st, off, s = v.get(i)
    print("  d=%d key=%d off=%d st=%s s=%r" % (d, i, o, st, (s or '')[:80]))
