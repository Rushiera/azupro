# -*- coding: utf-8 -*-
"""只读：抽取指定 offset 附近 ±window 内的标识符字符串（按出现顺序）。"""
import re
import sys

path = sys.argv[1]
centers = [int(x, 0) for x in sys.argv[2].split(",")]
window = int(sys.argv[3]) if len(sys.argv) > 3 else 50000
KEYS = (
    "version",
    "white",
    "show",
    "slot",
    "server",
    "patch",
    "package",
    "hot",
    "launch",
    "download",
    "url",
    "pkg",
    "close",
    "open",
    "force",
    "account",
    "uuid",
    "uid",
    "gate",
)

data = open(path, "rb").read()
for center in centers:
    start = max(0, center - window)
    end = min(len(data), center + window)
    chunk = data[start:end]
    print("== center=0x%X window=%d" % (center, window))
    seen = set()
    for m in re.finditer(rb"[A-Za-z_][A-Za-z0-9_]{2,40}", chunk):
        s = m.group().decode("ascii", "replace")
        low = s.lower()
        if not any(k in low for k in KEYS):
            continue
        if s in seen:
            continue
        seen.add(s)
        print("   0x%X %s" % (start + m.start(), s))
    print()
