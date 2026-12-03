# -*- coding: utf-8 -*-
"""只读：打印文件末 N 行。"""
import sys

path = sys.argv[1]
n = int(sys.argv[2]) if len(sys.argv) > 2 else 30
with open(path, "rb") as f:
    lines = f.read().splitlines()
for line in lines[-n:]:
    text = line.decode("utf-8", "replace")
    print(text.encode("gbk", "replace").decode("gbk"))
print("== total_lines=%d" % len(lines))
