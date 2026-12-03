# -*- coding: utf-8 -*-
"""只读：计算 Unity _h 后缀（djb2_xor / UTF-8）。"""
import sys


def h(s):
    v = 5381
    for c in s.encode("utf-8"):
        v = ((v * 33) ^ c) & 0xFFFFFFFF
    return v


for s in sys.argv[1:]:
    print("%s_h%d" % (s, h(s)))
