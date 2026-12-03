# -*- coding: utf-8 -*-
"""只读：按命令行词表扫描二进制文件（ASCII / UTF-16LE）。"""
import sys

path = sys.argv[1]
terms = sys.argv[2:]

data = open(path, "rb").read()
print("== %s (%d bytes)" % (path, len(data)))
for term in terms:
    for enc, label in ((term.encode("ascii", "ignore"), "a"), (term.encode("utf-16le"), "w")):
        hits = []
        start = 0
        while True:
            i = data.find(enc, start)
            if i < 0:
                break
            hits.append(i)
            start = i + 1
            if len(hits) >= 5:
                break
        if hits:
            print("   %-24s %s hits=%d %s" % (term, label, len(hits), hits))
print()
