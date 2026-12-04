# -*- coding: utf-8 -*-
"""通用二进制串扫描（任意文件，不要求 PE）——找 UTF-8 / UTF-16LE 出现位置。

用法：python bin_find.py <file> <needle> [out.json]
判据：count + 前 N 条 offset；只做定位，不做语义解释。
为什么不用 scan_bytes_needle.py：那个脚本要吃 PE 段表（GameAssembly.dll），
本脚本给 global-metadata.dat 这类裸文件用。
"""
import json
import os
import sys

path = sys.argv[1]
needle = sys.argv[2]
out_path = sys.argv[3] if len(sys.argv) > 3 else None

targets = [("utf8", needle.encode("utf-8")), ("utf16le", needle.encode("utf-16-le"))]
hits = []
CHUNK = 32 * 1024 * 1024
overlap = 512
with open(path, "rb") as f:
    base = 0
    prev = b""
    while True:
        buf = f.read(CHUNK)
        if not buf:
            break
        blob = prev + buf
        start = base - len(prev)
        for enc, pat in targets:
            i = 0
            while True:
                j = blob.find(pat, i)
                if j < 0:
                    break
                hits.append({"foff": start + j, "enc": enc})
                i = j + 1
        prev = blob[-overlap:]
        base += len(buf)

res = {"file": os.path.basename(path), "needle": needle, "count": len(hits),
       "hits": hits[:200]}
print(json.dumps(res, ensure_ascii=False))
if out_path:
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1)
