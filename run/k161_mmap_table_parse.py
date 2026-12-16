# -*- coding: utf-8 -*-
"""k161：解析 MMap 表头（LRGB/1001 · 大端）→ 行数 / 字段名 / 字段类型 / 数据区。

头（36 B，大端 u32）：
  +0 total · +4 "LRGB" · +8 "1001" · +12 rowCount · +16 dataLen? · +20 fpLen · +24 commentLen · +28 typeLen · +32 nameLen
随后：fingerprint(fpLen) · comments · types · names · data
types/names 段：重复 [u8 len][bytes]
用法：py-run workspace:azupro/raw/azupro/run/k161_mmap_table_parse.py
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


def parse_strs(seg):
    out = []
    p = 0
    while p < len(seg):
        ln = seg[p]
        p += 1
        if ln == 0:
            break
        if p + ln > len(seg):
            out.append(("BAD", ln))
            break
        out.append(seg[p:p + ln].decode("latin-1"))
        p += ln
    return out


def main():
    dec = open(DEC, "rb").read()
    entries = {n: o for n, o in json.load(open(IDX, encoding="utf-8"))["entries"]}
    for name in ("scene_mode", "world_city", "world_area", "game", "abbys_buff"):
        file_off = entries.get(name)
        if file_off is None:
            continue
        s = file_off - 4120
        total = be32(dec, s)
        tag = dec[s + 4:s + 8]
        ver = dec[s + 8:s + 12]
        rows = be32(dec, s + 12)
        f16 = be32(dec, s + 16)
        fp_len = be32(dec, s + 20)
        cm_len = be32(dec, s + 24)
        ty_len = be32(dec, s + 28)
        nm_len = be32(dec, s + 32)
        base = s + 36
        fp = dec[base:base + fp_len]
        types = parse_strs(dec[base + fp_len + cm_len:base + fp_len + cm_len + ty_len])
        names = parse_strs(dec[base + fp_len + cm_len + ty_len:base + fp_len + cm_len + ty_len + nm_len])
        data_start = base + fp_len + cm_len + ty_len + nm_len
        data_len = total - (data_start - s) if total else (len(dec) - data_start)
        print("=== %-14s file_off=%d start=%d total=%d tag=%s ver=%s rows=%d f16=%d fp=%d cm=%d ty=%d nm=%d"
              % (name, file_off, s, total, tag, ver, rows, f16, fp_len, cm_len, ty_len, nm_len))
        print("  fields=%s" % list(zip(names, types)))
        print("  data_start=%d data_len=%d row_width=%s" % (
            data_start, data_len, (data_len / rows) if rows else 0))
        print("  data_head=%s" % dec[data_start:data_start + 48].hex())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
