# -*- coding: utf-8 -*-
"""只读：列最近 N 分钟内被改过的文件（判「另一会话是否还在干活」）。

用法：py-run workspace:azupro/raw/azupro/run/newest_files.py <dir> [minutes=5] [limit=40]
判据：目录里没有新文件 = 该侧停手；有 = 对方仍在跑。
"""
import os
import sys
import time

p = sys.argv[1] if len(sys.argv) > 1 else "."
mins = float(sys.argv[2]) if len(sys.argv) > 2 else 5.0
limit = int(sys.argv[3]) if len(sys.argv) > 3 else 40

now = time.time()
cut = now - mins * 60
rows = []
try:
    for name in os.listdir(p):
        q = os.path.join(p, name)
        try:
            st = os.stat(q)
        except OSError:
            continue
        if st.st_mtime >= cut:
            rows.append((st.st_mtime, name, st.st_size, os.path.isdir(q)))
except Exception as e:
    print("ERR %s" % e)
    sys.exit(2)

rows.sort(reverse=True)
print("window=%.0f min · root=%s · hits=%d" % (mins, p, len(rows)))
for m, name, size, isdir in rows[:limit]:
    print("%s  %8d  %s%s"
          % (time.strftime("%H:%M:%S", time.localtime(m)), size, name, "/" if isdir else ""))
