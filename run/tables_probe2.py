# -*- coding: utf-8 -*-
import json, os, struct, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tables_selfscan as S

dec = open(S.DEC, "rb").read()
entries = json.load(open(S.IDX, encoding="utf-8"))["entries"]
warn_nonzero = []
bool_tables = []
for name, off in entries:
    t = S.Table(dec, off, name)
    if t.warn and t.rows > 0:
        warn_nonzero.append((name, t.rows, t.cols, t.row_width, t.types))
    if "bool" in t.types and len(bool_tables) < 8:
        bool_tables.append((name, t.rows, t.cols, t.row_width, t.types))
print("warn_nonzero:", len(warn_nonzero))
for w in warn_nonzero[:15]: print("  ", w)
print("bool tables:")
for b in bool_tables: print("  ", b)
