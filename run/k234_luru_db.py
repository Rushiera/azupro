# -*- coding: utf-8 -*-
"""k234_luru_db.py — 读 LurukaPS 的 SQLite（账号 / 角色 / 存档），只读。

为什么：LurukaPS 的持久层就是 `data/azur.sqlite`；要判断「它到底替我们做了多少事」，
看表结构与行数比看它源码快。

用法：
  py-run workspace:azupro/raw/azupro/run/k234_luru_db.py [--db <path>] [--table <name>] [--limit 5]

判据：每表给 行数；`--table` 时给列名 + 前 N 行（值截断到 120 字符）。
"""
import io
import os
import sqlite3
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DB = r"D:\Mau\WorkSpace\azupro\raw\azupro\raw\external\LurukaPS-src\LurukaPS-main\data\azur.sqlite"


def main(argv):
    db = DB
    table = None
    limit = 5
    i = 1
    while i < len(argv):
        if argv[i] == "--db":
            db = argv[i + 1]; i += 2
        elif argv[i] == "--table":
            table = argv[i + 1]; i += 2
        elif argv[i] == "--limit":
            limit = int(argv[i + 1]); i += 2
        else:
            i += 1
    if not os.path.exists(db):
        print("ERR|DB_NOT_FOUND|%s" % db)
        return 2
    con = sqlite3.connect("file:%s?mode=ro" % db.replace("\\", "/"), uri=True)
    con.row_factory = sqlite3.Row
    cur = con.cursor()
    tabs = [r[0] for r in cur.execute(
        "select name from sqlite_master where type='table' order by name")]
    print("=== %s ===" % os.path.basename(db))
    print("tables=%d" % len(tabs))
    rows = []
    for t in tabs:
        try:
            n = cur.execute('select count(*) from "%s"' % t).fetchone()[0]
        except sqlite3.Error as e:  # noqa: BLE001
            n = "ERR:%s" % e
        rows.append((t, n))
    for t, n in rows:
        print("  %-28s %s" % (t, n))
    if table:
        print("\n--- %s ---" % table)
        try:
            cur.execute('select * from "%s" limit %d' % (table, limit))
            cols = [d[0] for d in cur.description]
            print(" | ".join(cols))
            for r in cur.fetchall():
                vals = []
                for c in cols:
                    v = r[c]
                    s = "" if v is None else str(v)
                    vals.append(s[:120].replace("\n", " "))
                print(" | ".join(vals))
        except sqlite3.Error as e:  # noqa: BLE001
            print("ERR|%s" % e)
    con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
