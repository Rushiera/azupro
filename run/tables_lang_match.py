# -*- coding: utf-8 -*-
import struct, sys, json, re
from collections import defaultdict
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, r"D:\Mau\WorkSpace\azupro\raw\azupro\run")
import tables_selfscan as S
from k178_vstring import VStr

dec = open(S.DEC, "rb").read()
entries = dict(json.load(open(S.IDX, encoding="utf-8"))["entries"])
v = VStr()
num = re.compile(r"^\d{6,}$")
cache = {}
def vs(k):
    if k not in cache:
        st, _, s = v.get(k)
        cache[k] = s if st == "OK" else ""
    return cache[k]

core_numeric = {}
for name, off in entries.items():
    t = S.Table(dec, off, name)
    if not t.rows: continue
    sc = [c for c in range(t.cols) if (t.types[c] if c < len(t.types) else "?") == "string"]
    if not sc: continue
    ids = set()
    for r in range(t.rows):
        rb = t.row_base + r * t.row_width
        for c in sc:
            k = struct.unpack_from("<I", dec, rb + t.offs[c])[0]
            s = vs(k + 1024)
            if num.match(s):
                ids.add(int(s))
    if ids:
        core_numeric[name] = ids
print("core tables with numeric ids:", len(core_numeric), "distinct ids total:",
      len(set().union(*core_numeric.values())) if core_numeric else 0)

pos = 0; recs = []
while True:
    i = dec.find(b"LRGB", pos)
    if i < 0: break
    if dec[i+4:i+8] == b"1001" and i >= 4:
        t = S.Table(dec, i - 4 + 4120, "x")
        if t.cols == 2 and t.types == ["int64", "string"] and t.names == ["id", "value"]:
            recs.append(t)
    pos = i + 1
print("lang tables:", len(recs))

inv = defaultdict(list)
for cn, ids in core_numeric.items():
    for k in ids:
        inv[k].append(cn)

matched = 0; none = 0; pairs = []
for li, t in enumerate(recs):
    cnt = defaultdict(int)
    for r in range(t.rows):
        rb = t.row_base + r * t.row_width
        tid = struct.unpack_from("<Q", dec, rb + t.offs[0])[0]
        for cn in inv.get(tid, ()):
            cnt[cn] += 1
    if not cnt:
        none += 1; continue
    best = max(cnt.items(), key=lambda kv: kv[1])
    pairs.append((li, best[0], best[1], t.rows))
    matched += 1
print("matched", matched, "none", none)
for p in pairs[:15]: print("  ", p)
# collisions in best: multiple lang->same core?
from collections import Counter
c = Counter(best for _, best, _, _ in pairs)
print("cores with >1 lang table:", [(k, n) for k, n in c.items() if n > 1][:10])
