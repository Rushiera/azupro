# -*- coding: utf-8 -*-
"""只读：按字节区间列出 ASCII 字符串（含 offset）。"""
import re
import sys

path = sys.argv[1]
start = int(sys.argv[2], 0)
end = int(sys.argv[3], 0)
data = open(path, "rb").read()[start:end]
for m in re.finditer(rb"[\x20-\x7e]{2,}", data):
    print("0x%X %s" % (start + m.start(), m.group().decode("ascii", "replace")))
