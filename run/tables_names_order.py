# -*- coding: utf-8 -*-
import sys, json
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
# rerun a light version: reuse saved? just rebuild sets quickly from previous logic is slow; instead print sorted core names from k158 index filtered by having 'string' type
import struct
sys.path.insert(0, r"D:\Mau\WorkSpace\azupro\raw\azupro\run")
import tables_selfscan as S
dec = open(S.DEC, "rb").read()
entries = json.load(open(S.IDX, encoding="utf-8"))["entries"]
names = sorted(n for n, o in entries)
# print names around abbys
print(names[:40])
