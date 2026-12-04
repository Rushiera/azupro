# -*- coding: utf-8 -*-
"""二进制区域可打印串 dump——看 metadata 字符串表里某个名字的邻居。

用法：python bin_dump.py <file> <start> <end> [minlen]
判据：按 \0 分隔的可打印 ASCII/UTF-8 串序列；用来读 IL2CPP metadata 的
name 表邻域（类名 / 方法名 / 字段名在表里是连续存放的）。
"""
import sys

path = sys.argv[1]
start = int(sys.argv[2], 0)
end = int(sys.argv[3], 0)
minlen = int(sys.argv[4]) if len(sys.argv) > 4 else 3

with open(path, "rb") as f:
    f.seek(start)
    blob = f.read(max(0, end - start))

cur = bytearray()
cur_off = start
out = []
for i, b in enumerate(blob):
    if 32 <= b < 127:
        if not cur:
            cur_off = start + i
        cur.append(b)
    else:
        if len(cur) >= minlen:
            out.append((cur_off, cur.decode("ascii", "replace")))
        cur = bytearray()
if len(cur) >= minlen:
    out.append((cur_off, cur.decode("ascii", "replace")))

for off, s in out:
    print("0x%X\t%s" % (off, s))
