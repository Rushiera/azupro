# -*- coding: utf-8 -*-
"""k160：验证表 offset 是「文件绝对偏移」而非 content 相对偏移（差 contentStart=4120）。

用法：py-run workspace:azupro/raw/azupro/run/k160_offset_base.py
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


def main():
    dec = open(DEC, "rb").read()
    entries = json.load(open(IDX, encoding="utf-8"))["entries"]
    for name in ("abbys_buff", "scene_mode", "world_city", "game", "world_area", "world_borthpos"):
        off = next((o for n, o in entries if n == name), None)
        if off is None:
            continue
        for tag, s in (("off", off), ("off-4120", off - 4120)):
            if s < 0 or s + 64 > len(dec):
                continue
            print("=== %s %s=%d" % (name, tag, s))
            print("  hex=%s" % dec[s:s + 40].hex())
            print("  u32=%s" % [u32(dec, s + i) for i in range(0, 36, 4)])
            print("  asc=%s" % "".join(chr(c) if 32 <= c < 127 else "." for c in dec[s:s + 96]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
