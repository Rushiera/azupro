# -*- coding: utf-8 -*-
"""k163：读 scene_mode / world_city 的行（#116 / #115 判定）。

GetRowCount = m_Row - 3（3 行是 scheme 头）→ 数据行 = rows-3。
数据区 = data_start 起，每行 rowWidth = dataLen / (rows-3) 字节；int 列 LE。
用法：py-run workspace:azupro/raw/azupro/run/k163_mmap_rows.py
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


def parse_pairs(seg):
    out = []
    p = 0
    while p + 1 < len(seg):
        ln = seg[p]
        p += 1
        if ln == 0 or p + ln > len(seg):
            break
        out.append(seg[p:p + ln].decode("latin-1"))
        p += ln
        if p < len(seg) and seg[p] == 0x16:
            p += 1
    return out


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
    types = parse_pairs(deco[base + fp + cm:base + fp + cm + ty])
    names = parse_pairs(deco[base + fp + cm + ty:base + fp + cm + ty + nm])
    data_start = base + fp + cm + ty + nm
    return {"cols": cols, "rows": rows, "data_rows": rows - 3, "dl": dl,
            "types": types, "names": names, "data_start": data_start}


def main():
    dec = open(DEC, "rb").read()
    entries = {n: o for n, o in json.load(open(IDX, encoding="utf-8"))["entries"]}
    for name in ("scene_mode", "world_city"):
        t = table(dec, entries[name])
        print("=== %s cols=%d rows=%d data_rows=%d dataLen=%d rowWidth=%s" % (
            name, t["cols"], t["rows"], t["data_rows"], t["dl"],
            (t["dl"] / t["data_rows"]) if t["data_rows"] else 0))
        print("  names=%s" % t["names"])
        print("  types=%s" % t["types"])
        rw = t["dl"] // t["data_rows"] if t["data_rows"] else 0
        ds = t["data_start"]
        ids = []
        for r in range(min(t["data_rows"], rw and 60)):
            row = [le32(dec, ds + r * rw + 4 * c) for c in range(min(t["cols"], rw // 4))]
            ids.append(row[0] if row else None)
            if r < 12:
                print("  row%-2d %s" % (r, row[:8]))
        print("  first-col=%s" % ids[:60])
        print("  has3=%s" % (3 in ids))
        if name == "world_city":
            print("  has700=%s has701=%s" % (700 in ids, 701 in ids))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
