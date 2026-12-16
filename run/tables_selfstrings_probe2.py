# -*- coding: utf-8 -*-
import json, os, struct, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tables_selfscan as S
from k178_vstring import VStr

dec = open(S.DEC, "rb").read()
entries = dict(json.load(open(S.IDX, encoding="utf-8"))["entries"])
v = VStr()
comm_root = r"D:\Mau\WorkSpace\azupro\raw\azupro\tables\Tables"

def res(k):
    st, off, s = v.get(k)
    return s if st == "OK" else None

def check(table, idcol, textcol, n=6, delta=1024):
    t = S.Table(dec, entries[table], table)
    names = t.names; ci = names.index(textcol); idi = names.index(idcol) if idcol in names else 0
    comm = json.load(open(os.path.join(comm_root, table + ".json"), encoding="utf-8"))
    cmap = {str(r.get(idcol)): r for r in comm}
    shown = 0
    for r in range(t.rows):
        rb = t.row_base + r * t.row_width
        rid = struct.unpack_from("<I", dec, rb + t.offs[idi])[0]
        key = struct.unpack_from("<I", dec, rb + t.offs[ci])[0]
        crec = cmap.get(str(rid))
        cv = crec.get(textcol) if crec else "<no-comm>"
        a = res(key); b = res(key + delta)
        print("%s id=%s key=%d | base=%r | +%d=%r | comm=%r" % (table, rid, key, (a or '')[:30], delta, (b or '')[:30], str(cv)[:30]))
        shown += 1
        if shown >= n: break

check("hero", "id", "name", 6)
check("common_item", "id", "name", 4)
check("abbys_buff", "id", "name", 4)
check("world_borthpos", "id", "name", 3)
check("world_borthpos", "id", "borthPoint", 3)
