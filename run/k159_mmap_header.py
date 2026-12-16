# -*- coding: utf-8 -*-
"""k159：定位 MMap 表头起点并按 XCMMap 头（FIXED_HEADER_LEN=36 / ROW_TAG_START=12）解析字段名。

背景：索引给的 offset 处，`group` 出现在 +4；若字段名从 start+36 开始，则 start = off-32。
用法：py-run workspace:azupro/raw/azupro/run/k159_mmap_header.py
"""
import json
import os
import struct
import sys

RUN = os.path.dirname(os.path.abspath(__file__))
DEC = os.path.normpath(os.path.join(RUN, "..", "raw", "table-decoded", "content.bin"))
IDX = os.path.join(RUN, "k158_index.json")


def u32(b, o):
    return struct.unpack_from("<I", b, o)[0]


def i32(b, o):
    return struct.unpack_from("<i", b, o)[0]


def main():
    dec = open(DEC, "rb").read()
    idx = json.load(open(IDX, encoding="utf-8"))
    entries = {n: o for n, o in idx["entries"]}
    targets = ["scene_mode", "world_city", "game", "world_area", "world_borthpos", "abbys_buff"]
    for name in targets:
        off = entries.get(name)
        if off is None:
            continue
        print("=== %s off=%d" % (name, off))
        for delta in (-40, -36, -32, -16, -8, -4, 0, 4):
            s = off + delta
            if s < 0 or s + 24 > len(dec):
                continue
            print("  d=%+3d start=%d u32=%s asc=%s" % (
                delta, s, [u32(dec, s + i) for i in range(0, 24, 4)],
                "".join(chr(c) if 32 <= c < 127 else "." for c in dec[s:s + 24])))
        # 按 start=off-32 解析字段名
        for start in (off - 32, off - 36, off - 4):
            pos = start + 36
            names = []
            ok = True
            for _ in range(32):
                if pos >= len(dec):
                    ok = False
                    break
                ln = dec[pos]
                if ln == 0:
                    break
                if ln > 40 or pos + 1 + ln + 1 > len(dec):
                    ok = False
                    break
                nm = dec[pos + 1:pos + 1 + ln]
                if not all(32 <= c < 127 for c in nm):
                    ok = False
                    break
                typ = dec[pos + 1 + ln]
                names.append((nm.decode("latin-1"), typ))
                pos += 1 + ln + 1
                if len(names) >= 24:
                    break
            print("  start=%d fields(%d) ok=%s: %s" % (start, len(names), ok, names[:12]))
        # row 候选
        for start in (off - 32, off - 36, off - 4, off):
            if start + 16 <= len(dec):
                print("  start=%d row_u32@12=%d row_i32@12=%d tag0=%s" % (
                    start, u32(dec, start + 12), i32(dec, start + 12),
                    dec[start:start + 4].hex()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
