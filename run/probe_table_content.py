# -*- coding: utf-8 -*-
"""在 raw_* 大文件里找「表数据」证据：ASCII 串 / UTF-8 日文 / 表名关键字。

判据：
  - 若某文件是 `table_data.bytes`（mmap 表数据），应出现大量 ASCII 标识（字段名/表名）
    或 UTF-8 日文（文本列），且分布均匀（不是集中在头部）。
  - 若某文件是加密/压缩块（视频、音频、纹理流），三者应全部很低。

用法：py-run probe_table_content.py [文件路径...]（缺省取 raw_base top6）
"""
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res"
BASE = os.path.join(ROOT, "raw_base_package")
DEF = [
    "ldsdhmhgrenr0qw6wugqjw.r",  # 297 MB
    "ehsen1s8nsanjwh6bw3kq.r",   # 149 MB
    "sgxxa7se87k97fk2wumbma.r",  # 129 MB
    "cwrjt9xur6hjv2mol7ukg.r",   # 29 MB
    "z9rwn0ifzi0ngex7lgdya.r",   # 5 MB（偏移表形态）
    "d9jsxkzoc1iwlhbq0yow.r",    # 3.8 MB CRID（对照：音频，应无表特征）
]
targets = sys.argv[1:] or [os.path.join(BASE, f) for f in DEF]

ASCII = re.compile(rb"[\x20-\x7e]{8,}")
JP = re.compile(rb"(?:[\xe3\x81][\x81-\xbf]|[\xe3\x82][\x80-\x9f]|[\xe3\x82][\xa0-\xbf]|[\xe3\x83][\x80-\xbf])")
TABLE_KW = [b"td_game", b"TDGame", b"td_lang", b"TDLang", b"table_data", b"rowOffset", b"colOffset",
            b"tableName", b"MMap", b"mmap", b"fingerprint", b"fieldHead"]

CHUNK = 8 * 1048576


def scan(p):
    sz = os.path.getsize(p)
    spots = [0, sz // 2 - CHUNK // 2, max(0, sz - CHUNK)]
    print("\n== %s  %d B ==" % (os.path.basename(p), sz), flush=True)
    for idx, st in enumerate(spots):
        b = open(p, "rb").read(CHUNK) if st == 0 else _read_at(p, st, CHUNK)
        pr = sum(1 for c in b if 32 <= c < 127) / float(len(b))
        asc = ASCII.findall(b)
        jp = JP.findall(b)
        kwhit = {k.decode(): b.count(k) for k in TABLE_KW if b.count(k)}
        print("  chunk%d @%d  printable=%.3f  ascii8=%d  jp=%d  kw=%s"
              % (idx, st, pr, len(asc), len(jp), kwhit or "-"), flush=True)
        for s in asc[:6]:
            print("      %r" % s[:70], flush=True)


def _read_at(p, off, n):
    with open(p, "rb") as f:
        f.seek(off)
        return f.read(n)


for p in targets:
    if os.path.exists(p):
        scan(p)
    else:
        print("missing:", p, flush=True)
