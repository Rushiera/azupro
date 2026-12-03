# -*- coding: utf-8 -*-
"""只读：列目录顶层与文件数。"""
import os
import sys

p = sys.argv[1] if len(sys.argv) > 1 else "."
for name in sorted(os.listdir(p))[:80]:
    q = os.path.join(p, name)
    if os.path.isdir(q):
        n = sum(len(fs) for _, _, fs in os.walk(q))
        print("DIR  %-40s files=%d" % (name, n))
    else:
        print("FILE %-40s %d" % (name, os.path.getsize(q)))
