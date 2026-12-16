# -*- coding: utf-8 -*-
"""k162：按实测头布局解析 MMap 表（record = 索引 offset - contentStart 4120）。

record:
  +0 u32 LE total
  +4 "LRGB" +8 "1001"
  +12 u32 BE colCount · +16 u32 BE rowCount
  +20 fpLen · +24 commentLen · +28 typeLen · +32 nameLen（BE）
  +36 dataLen（LE）
  +40 起：fingerprint / comments / types / names / data
types/names 段：重复 [u8 len][bytes]
用法：py-run workspace:azupro/raw/azupro/run/k162_mmap_tables2.py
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


def parse_strs(seg):
    out = []
    p = 0
    while p < len(seg):
        ln = seg[p]
        p += 1
        if ln == 0:
            break
        if p + ln > len(seg):
            out.append("BAD")
            break
        try:
            out.append(seg[p:p + ln].decode("ascii"))
        except Exception:
            out.append(seg[p:p + ln].hex())
        p += ln
    return out


def main():
    dec = open(DEC, "rb").read()
    entries = {n: o for n, o in json.load(open(IDX, encoding="utf-8"))["entries"]}
    for name in ("scene_mode", "world_city", "world_area", "game", "abbys_buff"):
        off = entries.get(name)
        if off is None:
            continue
        s = off - 4120
        total = le32(dec, s)
        tag = dec[s + 4:s + 8]
        ver = dec[s + 8:s + 12]
        cols = be32(dec, s + 12)
        rows = be32(dec, s + 16)
        fp = be32(dec, s + 20)
        cm = be32(dec, s + 24)
        ty = be32(dec, s + 28)
        nm = be32(dec, s + 32)
        dl_le = le32(dec, s + 36)
        dl_be = be32(dec, s + 36)
        base = s + 40
        types = parse_strs(dec[base + fp + cm:base + fp + cm + ty])
        names = parse_strs(dec[base + fp + cm + ty:base + fp + cm + ty + nm])
        data_start = base + fp + cm + ty + nm
        print("=== %-14s off=%d total=%d tag=%s ver=%s cols=%d rows=%d fp=%d cm=%d ty=%d nm=%d dataLen(le)=%d(be)=%d"
              % (name, off, total, tag, ver, cols, rows, fp, cm, ty, nm, dl_le, dl_be))
        print("  types=%s" % types[:32])
        print("  names=%s" % names[:32])
        print("  data_start=%d head=%s" % (data_start, dec[data_start:data_start + 64].hex()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
