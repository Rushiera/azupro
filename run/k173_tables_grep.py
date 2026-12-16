# -*- coding: utf-8 -*-
"""k173_tables_grep.py —— 2264 表名检索（关键词过滤 + 可选行数概览）。

为什么单独一个工具：k166 --list 会一次吐 2264 行（≈40 KB），前文装不下；
找表时真正的动作是「按关键词收窄」，本脚本只输出命中项。

用法：
  py-run workspace:azupro/raw/azupro/run/k173_tables_grep.py world              # 表名含 world
  py-run workspace:azupro/raw/azupro/run/k173_tables_grep.py borth,birth,spawn  # 逗号分隔，任一命中
  py-run workspace:azupro/raw/azupro/run/k173_tables_grep.py "" --head 30       # 前 30 个表名
  py-run workspace:azupro/raw/azupro/run/k173_tables_grep.py borth --rows       # 命中项 + 行数（读容器头）

判据：命中数 <= 40 时可读；命中过多说明关键词太宽。
边界：只读 k158_index.json 与 content.bin，不写盘。
"""
import json
import os
import struct
import sys

RUN = os.path.dirname(os.path.abspath(__file__))
DEC = os.path.normpath(os.path.join(RUN, "..", "raw", "table-decoded", "content.bin"))
IDX = os.path.join(RUN, "k158_index.json")


def be32(b, o):
    return struct.unpack_from(">I", b, o)[0]


def main():
    argv = sys.argv[1:]
    kws = []
    want_rows = False
    head = 0
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--rows":
            want_rows = True
        elif a == "--head":
            i += 1
            head = int(argv[i])
        elif not a.startswith("-"):
            kws = [k.strip().lower() for k in a.split(",") if k.strip()]
        i += 1

    with open(IDX, "r", encoding="utf-8") as f:
        idx = json.load(f)
    # 实测形态：{"entries": [[name, off], ...], ...}（k158 产物）
    if isinstance(idx, dict):
        items = idx.get("entries") or idx.get("tables") or []
    else:
        items = idx

    dec = None
    if want_rows:
        with open(DEC, "rb") as f:
            dec = f.read()

    hit = 0
    for name, off in items:
        if kws and not any(k in name.lower() for k in kws):
            continue
        hit += 1
        if head and hit > head:
            break
        line = "%-48s off=%-10d" % (name, off)
        if want_rows:
            s = off - 4120
            if 0 <= s and s + 40 <= len(dec) and dec[s + 4:s + 8] == b"LRGB":
                cols = be32(dec, s + 12)
                rows = be32(dec, s + 16)
                line += " cols=%-3d rows=%-5d data=%d" % (cols, rows, rows - 3)
            else:
                line += " <no LRGB header>"
        print(line)
    print("== matched=%d total=%d" % (hit, len(items)))


if __name__ == "__main__":
    main()
