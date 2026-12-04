# -*- coding: utf-8 -*-
"""在常见运行时目录里找表数据文件（table_data.bytes / NewTable* / Config/Table）。

用法：py-run k128_find_tables.py
只读遍历，命中即打印绝对路径 + 大小。
"""
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOTS = [
    os.path.expandvars(r"%USERPROFILE%\AppData\LocalLow"),
    os.path.expandvars(r"%USERPROFILE%\AppData\Local"),
    os.path.expandvars(r"%USERPROFILE%\AppData\Roaming"),
    r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP",
]
KEY = ("table", "newtable", "mmap", "tdgame", "config")

n_hit = 0
n_dir = 0
for root in ROOTS:
    if not os.path.isdir(root):
        continue
    print("\n== walk %s" % root, flush=True)
    for dirpath, dirnames, filenames in os.walk(root):
        n_dir += 1
        low = dirpath.lower()
        for name in dirnames + filenames:
            ln = name.lower()
            if any(k in ln for k in ("newtable", "table_data", "tabledata")):
                p = os.path.join(dirpath, name)
                try:
                    sz = os.path.getsize(p) if os.path.isfile(p) else -1
                except Exception:
                    sz = -1
                print("  HIT %s  %d" % (p, sz), flush=True)
                n_hit += 1
        if n_dir > 200000:
            break
print("\ndirs_walked=%d hits=%d" % (n_dir, n_hit), flush=True)
