# -*- coding: utf-8 -*-
"""在「原文件」包里按内容找表数据（raw 包没有 UnityFS 头，是明文/加密原文件）。

用法：py-run k112_raw_scan.py [前KB] [包名...]
做法：读每个文件前 N KB，搜 ASCII 特征：TD + 大写、table、hero、json、field。
判据：命中且上下文像「表名 / 字段名」= 候选表文件。
"""
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res"
KB = int(sys.argv[1]) if len(sys.argv) > 1 else 128
PKGS = sys.argv[2:] or ["raw_streaming_package", "raw_nostreaming_package", "raw_base_package", "static_package"]
N = KB * 1024

PATS = [
    ("TDGame", re.compile(rb"TD[A-Z][A-Za-z]{3,}")),
    ("table", re.compile(rb"[Tt][Aa][Bb][Ll][Ee][A-Za-z_]{2,}")),
    ("hero", re.compile(rb"hero[A-Za-z_]{2,}")),
    ("json", re.compile(rb"[\{][\"][a-zA-Z_]{2,}[\"]\s*:")),
]

for pkg in PKGS:
    d = os.path.join(BASE, pkg)
    if not os.path.isdir(d):
        continue
    files = sorted(f for f in os.listdir(d) if f.endswith(".r"))
    print("\n== %s  n=%d (scan first %d KB)" % (pkg, len(files), KB), flush=True)
    hits = {}
    for i, f in enumerate(files):
        p = os.path.join(d, f)
        try:
            with open(p, "rb") as fh:
                head = fh.read(N)
        except Exception as e:
            continue
        for name, pat in PATS:
            m = pat.search(head)
            if m:
                hits.setdefault(name, []).append((f, os.path.getsize(p), m.start(), head[max(0, m.start() - 20):m.start() + 60]))
        if i % 5000 == 0 and i:
            print("   ...%d/%d" % (i, len(files)), flush=True)
    for name, v in hits.items():
        print("  [%s] hits=%d" % (name, len(v)), flush=True)
        for f, sz, at, ctx in v[:8]:
            pr = "".join(chr(c) if 32 <= c < 127 else "." for c in ctx)
            print("     %-26s %10d @%d |%s|" % (f, sz, at, pr), flush=True)
