# -*- coding: utf-8 -*-
"""k158：修正版表索引解析 + 取 scene_mode / world_city / game 表头（#102 / #116）。

索引格式（k157 实测反推）：u32 count · 然后 count × { u32 nameLen · name · u32 offset }
（offset 相对 content 起点；表中未见 size 字段）
用法：py-run workspace:azupro/raw/azupro/run/k158_mmap_tables.py
"""
import json
import os
import struct
import sys

RUN = os.path.dirname(os.path.abspath(__file__))
DEC = os.path.normpath(os.path.join(RUN, "..", "raw", "table-decoded", "content.bin"))
OUT = os.path.join(RUN, "k158_index.json")


def u32(b, o):
    return struct.unpack_from("<I", b, o)[0]


def i32(b, o):
    return struct.unpack_from("<i", b, o)[0]


def main():
    dec = open(DEC, "rb").read()
    count = u32(dec, 0)
    pos = 4
    entries = []
    ok = True
    for i in range(count):
        if pos + 4 > len(dec):
            ok = False
            break
        nlen = u32(dec, pos)
        pos += 4
        if nlen <= 0 or nlen > 128 or pos + nlen + 4 > len(dec):
            print("BAD i=%d nlen=%d pos=%d" % (i, nlen, pos))
            ok = False
            break
        name = dec[pos:pos + nlen]
        pos += nlen
        off = u32(dec, pos)
        pos += 4
        if not all(32 <= c < 127 or c in (0x5f,) for c in name):
            print("NONPRINT i=%d name=%s" % (i, name[:32]))
        entries.append((name.decode("latin-1"), off))
    print("count=%d parsed=%d pos_end=%d ok=%s" % (count, len(entries), pos, ok))
    if ok:
        offs = [o for _, o in entries]
        print("off_first=%d off_last=%d monotonic=%s min=%d" % (
            offs[0], offs[-1], all(b >= a for a, b in zip(offs, offs[1:])), min(offs)))
        print("first5=%s" % entries[:5])
    json.dump({"count": count, "pos_end": pos, "entries": entries}, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False)
    print("saved", OUT)
    want = ("scene_mode", "SceneMode", "world_city", "game", "world_area", "world_borthpos", "lang_common")
    hits = [e for e in entries if e[0] in want or "scene" in e[0].lower()]
    for name, off in hits[:20]:
        print("== %-24s off=%d" % (name, off))
        if 0 <= off < len(dec):
            head = dec[off:off + 96]
            print("   hex=%s" % head[:64].hex())
            print("   u32=%s" % [u32(head, i) for i in range(0, 48, 4)])
            print("   asc=%s" % "".join(chr(c) if 32 <= c < 127 else "." for c in head))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
