# -*- coding: utf-8 -*-
import struct, sys, os
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tables_selfscan as S

dec = open(S.DEC, "rb").read()
for val in [433804581798144, 38654705664256, 4337921263927808, 42953967927552]:
    le8 = struct.pack("<Q", val)
    le4 = struct.pack("<I", val & 0xFFFFFFFF)
    print(val, "hex", hex(val), "u64le hits", dec.count(le8), "u32le hits", dec.count(le4))
# which tables use long as key column?
idx = S.json.load(open(S.IDX, encoding="utf-8"))["entries"]
long_keys = []
for name, off in idx:
    t = S.Table(dec, off, name)
    if t.types and t.types[0] == "long" and t.rows > 0:
        long_keys.append((name, t.rows, t.cols))
print("tables with long key:", len(long_keys))
for x in long_keys[:40]: print("  ", x)
