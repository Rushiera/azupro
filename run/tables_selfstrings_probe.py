# -*- coding: utf-8 -*-
import json, os, re, struct, sys, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tables_selfscan as S
from k178_vstring import VStr

dec = open(S.DEC, "rb").read()
entries = json.load(open(S.IDX, encoding="utf-8"))["entries"]
v = VStr()
keys = []
for name, off in entries[:120]:
    t = S.Table(dec, off, name)
    sc = [c for c in range(t.cols) if (t.types[c] if c < len(t.types) else "?") == "string"]
    if not sc or not t.rows: continue
    for r in range(min(t.rows, 6)):
        rb = t.row_base + r * t.row_width
        for c in sc:
            keys.append((name, r, t.names[c] if c < len(t.names) else "?", struct.unpack_from("<I", dec, rb + t.offs[c])[0]))
print("sample keys:", len(keys))
t0 = time.time()
num = re.compile(r"^-?\d+$")
cls = {"num": 0, "text": 0, "guid": 0, "fail": 0}
samples = {}
for name, r, col, k in keys:
    st, off, s = v.get(k)
    if st != "OK":
        cls["fail"] += 1; samples.setdefault("fail", (name, col, k, st)); continue
    if num.match(s):
        cls["num"] += 1; samples.setdefault("num", (name, col, k, s))
    elif re.match(r"^[0-9a-f]{8}-[0-9a-f]{4}-", s):
        cls["guid"] += 1; samples.setdefault("guid", (name, col, k, s))
    else:
        cls["text"] += 1; samples.setdefault("text", (name, col, k, s))
print("elapsed %.2fs" % (time.time() - t0), cls)
for k, s in samples.items():
    print(" sample", k, s)
# show a few actual text rows by table
shown = 0
for name, r, col, k in keys:
    st, off, s = v.get(k)
    if st == "OK" and not num.match(s) and shown < 8:
        print("  text:", name, "row", r, col, "->", repr(s[:80])); shown += 1
