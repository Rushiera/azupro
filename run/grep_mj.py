# -*- coding: utf-8 -*-
"""MJLog 关键词提取（只读取证）：grep_mj.py <regex> [tailN]。
默认读 PersistentDataPath/Log 下 mtime 最新的 MJLog。"""
import pathlib
import re
import sys

LOGDIR = pathlib.Path(r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\PersistentDataPath\Log")
kw = sys.argv[1] if len(sys.argv) > 1 else "i18n"
tail = int(sys.argv[2]) if len(sys.argv) > 2 else 40
name_filter = sys.argv[3] if len(sys.argv) > 3 else ""
pat = re.compile(kw, re.I)
files = sorted(LOGDIR.glob("MJLog_*.log"), key=lambda p: p.stat().st_mtime)
if name_filter:
    files = [p for p in files if name_filter in p.name]
if not files:
    sys.exit("ERR|NO_MJLOG|%s|filter=%s" % (LOGDIR, name_filter))
P = files[-1]
with open(P, "r", encoding="utf-8", errors="replace") as f:
    lines = f.readlines()
hits = [(i + 1, ln.rstrip()[:300]) for i, ln in enumerate(lines) if pat.search(ln)]
print("file=%s lines=%d hits=%d" % (P.name, len(lines), len(hits)))
for n, t in hits[-tail:]:
    print(n, t)
