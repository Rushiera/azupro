# -*- coding: utf-8 -*-
"""k161：离线读表（hero 表 id 列表 + game 表 title/value 行）。

用途：给 `PlayerData.heros_info.heros[].conf_id` 与 `group_mgrs` 编队找**真实存在的 hero 配置 id**，
     不再猜（当前 mk_sc_enter_data.py 的默认 conf=1001 未验证是否在表内）。

数据面：`raw/table-decoded/content.bin`（MMap 容器解码后）+ `run/k158_index.json`（2264 表名→文件绝对偏移）。
表头解析沿用 k164（data_start 后：[u32 rowWidth][u32 offTableLen=rows*4][offTable][rows]）。

用法：
  py-run workspace:azupro/raw/azupro/run/k161_tables_probe.py            # hero 前 30 行 id + game 前 25 行
  py-run workspace:azupro/raw/azupro/run/k161_tables_probe.py hero 60    # 指定表与前 N 行
"""
import json
import os
import struct
import sys

RUN = os.path.dirname(os.path.abspath(__file__))
DEC = os.path.normpath(os.path.join(RUN, "..", "raw", "table-decoded", "content.bin"))
IDX = os.path.join(RUN, "k158_index.json")
CONTENT_START = 4120


def be32(b, o):
    return struct.unpack_from(">I", b, o)[0]


def le32(b, o):
    return struct.unpack_from("<I", b, o)[0]


def table(deco, off):
    s = off - CONTENT_START
    cols = be32(deco, s + 12)
    rows = be32(deco, s + 16)
    fp = be32(deco, s + 20)
    cm = be32(deco, s + 24)
    ty = be32(deco, s + 28)
    nm = be32(deco, s + 32)
    dl = le32(deco, s + 36)
    base = s + 40
    data_start = base + fp + cm + ty + nm
    return cols, rows, dl, data_start


def cell_str(deco, v):
    """把 u32 cell 当字符串偏移试读（表内字符串池多为 `[u32 len][utf8]`）。返回 None 表示不像字符串。"""
    if v <= 0 or v >= len(deco) - 4:
        return None
    try:
        n = le32(deco, v)
        if 0 < n <= 200:
            raw = deco[v + 4:v + 4 + n]
            if len(raw) == n:
                s = raw.decode("utf-8")
                if s.isprintable():
                    return s
    except Exception:
        pass
    return None


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    wanted = sys.argv[1] if len(sys.argv) > 1 else ""
    n_show = int(sys.argv[2]) if len(sys.argv) > 2 else 30
    deco = open(DEC, "rb").read()
    entries = {n: o for n, o in json.load(open(IDX, encoding="utf-8"))["entries"]}
    print("content.bin=%d B tables=%d" % (len(deco), len(entries)))
    names = [wanted] if wanted else ["hero", "game"]
    for name in names:
        if name not in entries:
            print("== %s: NOT IN INDEX" % name)
            continue
        cols, rows, dl, ds = table(deco, entries[name])
        n = rows - 3
        rw = le32(deco, ds)
        offlen = le32(deco, ds + 4)
        rb = ds + 8 + offlen
        print("== %s cols=%d rows=%d data_rows=%d rowWidth=%d offLen=%d(expect %d) rows_base=%d"
              % (name, cols, rows, n, rw, offlen, n * 4, rb))
        for r in range(min(n_show, n)):
            vals = [le32(deco, rb + r * rw + 4 * c) for c in range(cols)]
            extra = []
            for v in vals:
                s = cell_str(deco, v)
                if s is not None:
                    extra.append(repr(s))
            print("  row[%d]=%s%s" % (r, vals, ("  str=" + ",".join(extra)) if extra else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
