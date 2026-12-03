# -*- coding: utf-8 -*-
"""只读：列出包含指定子串的可打印 ASCII / UTF-16LE 串（含偏移）。"""
import re
import sys

path = sys.argv[1]
needles = [n.lower() for n in sys.argv[2:]]
data = open(path, "rb").read()
print("== %s (%d bytes)" % (path, len(data)))

for label, pat in (("a", rb"[\x20-\x7e]{4,}"), ("w", rb"(?:[\x20-\x7e]\x00){4,}")):
    enc = "ascii" if label == "a" else "utf-16le"
    for m in re.finditer(pat, data):
        try:
            s = m.group().decode(enc)
        except Exception:
            continue
        low = s.lower()
        if any(n in low for n in needles):
            print("0x%X %s %s" % (m.start(), label, s))
print()
