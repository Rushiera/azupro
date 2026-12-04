# -*- coding: utf-8 -*-
"""去掉文件开头的 UTF-8 BOM（保持 ccbp 档案无 BOM 的一致性）。用法：py-run run/k162_strip_bom.py <path>"""
import sys

p = sys.argv[1]
raw = open(p, "rb").read()
if raw.startswith(b"\xef\xbb\xbf"):
    open(p, "wb").write(raw[3:])
    print("stripped BOM: %s -> %d B" % (p, len(raw) - 3))
else:
    print("no BOM: %s" % p)
