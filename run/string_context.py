# -*- coding: utf-8 -*-
"""只读：抽取指定字节附近的 UTF-16LE / ASCII 字符串。"""
import re
import sys


def extract(path, needle, before=3000, after=3000):
    data = open(path, "rb").read()
    for enc in ("utf-16le", "ascii"):
        nb = needle.encode(enc)
        start = 0
        while True:
            i = data.find(nb, start)
            if i < 0:
                break
            start = i + 1
            chunk = data[max(0, i - before) : i + after]
            print("== %s @%d (%s)" % (needle, i, enc))
            strs = []
            for m in re.finditer(rb"(?:[\x20-\x7e]\x00){4,}", chunk):
                try:
                    s = m.group().decode("utf-16le")
                except Exception:
                    continue
                strs.append(s)
            for s in strs[-60:]:
                print("   w:", s)
            strs2 = []
            for m in re.finditer(rb"[\x20-\x7e]{4,}", chunk):
                strs2.append(m.group().decode("ascii", "replace"))
            for s in strs2[-60:]:
                print("   a:", s)
            print()


if __name__ == "__main__":
    extract(sys.argv[1], sys.argv[2])
