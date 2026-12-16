"""luru_req_tail.py — 读 LurukaPS 存档库 request_log 的最近 N 条 + 窗口内 msgId 计数。

用法：py-run run/luru_req_tail.py [N=60] [window_min=30]
判据：输出「最近 N 条（id desc）」与「最近 window_min 分钟内 msgId × 次数」两段。
为什么：k234_luru_db.py 的 --limit 取的是 id 升序最早 N 条，看不了「刚才发了什么」。
"""
import io
import os
import sqlite3
import sys
import time

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

DB = "D:/Mau/WorkSpace/azupro/raw/azupro/raw/external/LurukaPS-src/LurukaPS-main/data/azur.sqlite"


def main(argv):
    n = int(argv[1]) if len(argv) > 1 and argv[1].isdigit() else 60
    win = int(argv[2]) if len(argv) > 2 and argv[2].isdigit() else 30
    if not os.path.isfile(DB):
        print("NO_DB " + DB)
        return 2
    con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    cur = con.cursor()
    cur.execute("select count(*), max(id) from request_log")
    total, maxid = cur.fetchone()
    print("request_log total=%d max_id=%s" % (total, maxid))
    cur.execute("select id, message_id, status, created_at from request_log order by id desc limit ?", (n,))
    rows = cur.fetchall()
    print("--- last %d (id desc) ---" % len(rows))
    for r in rows:
        ts = time.strftime("%m-%d %H:%M:%S", time.localtime(r[3] / 1000.0))
        print("%8s | %-6s | %-4s | %s" % (r[0], r[1], r[2], ts))
    if rows:
        since = rows[0][3] - win * 60 * 1000
        cur.execute(
            "select message_id, count(*) c, min(created_at), max(created_at) from request_log "
            "where created_at >= ? group by message_id order by c desc", (since,))
        agg = cur.fetchall()
        print("--- window %d min (since %s) : %d msgIds ---"
              % (win, time.strftime("%m-%d %H:%M:%S", time.localtime(since / 1000.0)), len(agg)))
        for m, c, mn, mx in agg:
            print("%-6s x%-4d %s .. %s" % (m, c,
                                           time.strftime("%H:%M:%S", time.localtime(mn / 1000.0)),
                                           time.strftime("%H:%M:%S", time.localtime(mx / 1000.0))))
    con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
