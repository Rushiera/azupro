# -*- coding: utf-8 -*-
"""在文件里找若干字节串，打印全部偏移（十六进制）。

用法：py-run find_bytes.py <file> <needle1> [needle2 ...]
needle 支持：纯文本，或 hex:xxyy 形态。
"""
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

path = sys.argv[1]
needles = []
for a in sys.argv[2:]:
    if a.startswith("hex:"):
        needles.append((a, bytes.fromhex(a[4:])))
    else:
        needles.append((a, a.encode("utf-8")))

data = open(path, "rb").read()
print("file=%s bytes=%d" % (path, len(data)))
for label, nd in needles:
    idxs = []
    i = 0
    while True:
        j = data.find(nd, i)
        if j < 0:
            break
        idxs.append(j)
        i = j + 1
        if len(idxs) >= 20:
            break
    print("  %-28s hits=%d %s" % (label, len(idxs), [hex(x) for x in idxs]))
