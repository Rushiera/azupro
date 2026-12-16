# -*- coding: utf-8 -*-
"""k161b：content.bin 偏移 hexdump + ascii + 邻近 u32（定位表内字符串池格式）。

用法：
  py-run workspace:azupro/raw/azupro/run/k161b_hexdump.py 931400 256
  py-run workspace:azupro/raw/azupro/run/k161b_hexdump.py 931400 256 --find AVATAR_HERO_ID
"""
import os
import struct
import sys

DEC = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                    "..", "raw", "table-decoded", "content.bin"))


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    off = int(sys.argv[1], 0) if len(sys.argv) > 1 else 0
    n = int(sys.argv[2], 0) if len(sys.argv) > 2 else 256
    deco = open(DEC, "rb").read()
    if off >= len(deco):
        print("ERR|OFFSET_OUT_OF_RANGE|%d>=%d" % (off, len(deco)))
        return 1
    chunk = deco[off:off + n]
    for i in range(0, len(chunk), 16):
        row = chunk[i:i + 16]
        hx = " ".join("%02x" % b for b in row)
        asc = "".join(chr(b) if 32 <= b < 127 else "." for b in row)
        print("%08x  %-47s  %s" % (off + i, hx, asc))
    # 邻近 u32（小端与大端各一组）
    base = off - (off % 4)
    print("-- u32 LE @%d:" % base)
    print("   " + " ".join("%d" % v for v in struct.unpack_from("<%dI" % (n // 4), deco, base)))
    if "--find" in sys.argv:
        needle = sys.argv[sys.argv.index("--find") + 1].encode("utf-8")
        pos = -1
        hits = 0
        while True:
            pos = deco.find(needle, pos + 1)
            if pos < 0:
                break
            hits += 1
            print("FIND %r @%d  pre8=%s" % (needle.decode(), pos, deco[pos - 8:pos].hex()))
            if hits >= 10:
                break
        print("find_hits=%d" % hits)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
