# -*- coding: utf-8 -*-
"""k289_reqlog_tail.py — 只读 LurukaPS `request_log` 的时间窗 / 尾部序列。

为什么：客户端侧「弹了错误提示 / 任务没发」只能看到现象，要知道是哪条协议，
得按时间戳对齐服务端收到的请求序列（`request_log.created_at` 是毫秒 epoch）。

用法：
  py-run workspace:azupro/raw/azupro/run/k289_reqlog_tail.py [--db <path>] [--limit 60]
        [--since <epoch_ms>] [--until <epoch_ms>] [--msg 9853] [--status ok]

判据：每行 `id | 本地时刻 | ts_ms | msgId | status`；末行给窗口内总条数与 msgId 分布 top。
"""
import os
import sqlite3
import sys
from collections import Counter
from datetime import datetime

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DB = r"D:\Mau\WorkSpace\azupro\raw\azupro\raw\external\LurukaPS-src\LurukaPS-main\data\azur.sqlite"


def main(argv):
    db = DB
    limit = 60
    since = None
    until = None
    msg = None
    status = None
    i = 1
    while i < len(argv):
        a = argv[i]
        if a == "--db":
            db = argv[i + 1]; i += 2
        elif a == "--limit":
            limit = int(argv[i + 1]); i += 2
        elif a == "--since":
            since = int(argv[i + 1]); i += 2
        elif a == "--until":
            until = int(argv[i + 1]); i += 2
        elif a == "--msg":
            msg = int(argv[i + 1]); i += 2
        elif a == "--status":
            status = argv[i + 1]; i += 2
        else:
            i += 1
    if not os.path.exists(db):
        print("ERR|DB_NOT_FOUND|%s" % db)
        return 2

    con = sqlite3.connect("file:%s?mode=ro" % db.replace("\\", "/"), uri=True)
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    where = []
    args = []
    if since is not None:
        where.append("created_at >= ?"); args.append(since)
    if until is not None:
        where.append("created_at <= ?"); args.append(until)
    if msg is not None:
        where.append("message_id = ?"); args.append(msg)
    if status is not None:
        where.append("status = ?"); args.append(status)
    w = (" where " + " and ".join(where)) if where else ""

    total = cur.execute("select count(*) from request_log" + w, args).fetchone()[0]
    print("=== request_log%s ===" % (w or ""))
    print("matched=%d" % total)

    rows = list(cur.execute(
        "select id, message_id, status, created_at from request_log%s "
        "order by id desc limit ?" % w, args + [limit]))
    rows.reverse()
    for r in rows:
        ts = r["created_at"]
        try:
            t = datetime.fromtimestamp(ts / 1000.0).strftime("%H:%M:%S.%f")[:12]
        except Exception:  # noqa: BLE001
            t = "?"
        print("%6d | %s | %13d | %6d | %s" % (
            r["id"], t, ts, r["message_id"], r["status"]))

    if rows:
        c = Counter(r[0] for r in cur.execute(
            "select message_id from request_log" + w, args))
        top = ", ".join("%d×%d" % (k, v) for k, v in c.most_common(12))
        print("msgIds: %s" % top)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
