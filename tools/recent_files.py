# -*- coding: utf-8 -*-
"""只读：列出目录下最近修改的 N 个文件（mtime 倒序，含大小）。

用法：recent_files.py <dir> [n] [glob]
"""
import glob
import os
import sys
import time

d = sys.argv[1]
n = int(sys.argv[2]) if len(sys.argv) > 2 else 20
pat = sys.argv[3] if len(sys.argv) > 3 else "*"
rows = []
for p in glob.glob(os.path.join(d, pat)):
    if not os.path.isfile(p):
        continue
    st = os.stat(p)
    rows.append((st.st_mtime, st.st_size, p))
rows.sort(reverse=True)
print("== %s (matched %d)" % (d, len(rows)))
for mt, sz, p in rows[:n]:
    print("%s %10d %s" % (time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(mt)), sz, os.path.basename(p)))
