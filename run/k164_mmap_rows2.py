# -*- coding: utf-8 -*-
"""k164：修正数据区起点（data_start 后：[u32 rowWidth][u32 offTableLen=rows*4][offTable][rows]）。

用法：py-run workspace:azupro/raw/azupro/run/k164_mmap_rows2.py
"""
import json
import os
import struct
import sys

RUN = os.path.dirname(os.path.abspath(__file__))
DEC = os.path.normpath(os.path.join(RUN, "..", "raw", "table-decoded", "content.bin"))
IDX = os.path.join(RUN, "k158_index.json")


def be32(b, o):
    return struct.unpack_from(">I", b, o)[0]


def le32(b, o):
    return struct.unpack_from("<I", b, o)[0]


def table(deco, off):
    s = off - 4120
    cols = be32(deco, s + 12)
    rows = be32(deco, s + 16)
    fp = be32(deco, s + 20)
    cm = be32(deco, s + 24)
    ty = be32(deco, s + 28)
    nm = be32(deco, s + 32)
    dl = le32(deco, s + 36)
    base = s + 40
    data_start = base + fp + cm + ty + nm
    return cols, rows, dl, data_start


def main():
    dec = open(DEC, "rb").read()
    entries = {n: o for n, o in json.load(open(IDX, encoding="utf-8"))["entries"]}
    for name in ("scene_mode", "world_city", "game"):
        off = entries[name]
        cols, rows, dl, ds = table(dec, off)
        n = rows - 3
        rw = le32(dec, ds)
        offlen = le32(dec, ds + 4)
        rb = ds + 8 + offlen
        print("=== %s cols=%d rows=%d data_rows=%d rowWidth=%d offLen=%d(expect %d) rows_base=%d"
              % (name, cols, rows, n, rw, offlen, n * 4, rb))
        ids = []
        for r in range(n):
            ids.append(le32(dec, rb + r * rw))
        print("  ids=%s" % ids[:80])
        print("  has3=%s" % (3 in ids))
        if name == "world_city":
            print("  has700=%s has701=%s" % (700 in ids, 701 in ids))
            for mid in (700, 701):
                if mid in ids:
                    r = ids.index(mid)
                    row = [le32(dec, rb + r * rw + 4 * c) for c in range(cols)]
                    print("  row(%d)=%s" % (mid, row))
        if name == "scene_mode" and 3 in ids:
            r = ids.index(3)
            row = [le32(dec, rb + r * rw + 4 * c) for c in range(cols)]
            print("  row(3)=%s" % row)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
