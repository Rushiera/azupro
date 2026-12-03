# -*- coding: utf-8 -*-
"""只读：按关键词过滤文本文件行。"""
import sys

path = sys.argv[1]
kws = sys.argv[2:]
with open(path, "rb") as f:
    for i, raw in enumerate(f, 1):
        text = raw.decode("utf-8", "replace")
        if any(k in text for k in kws):
            line = "%d: %s" % (i, text.rstrip())
            print(line.encode("gbk", "replace").decode("gbk"))
