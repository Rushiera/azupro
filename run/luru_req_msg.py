"""luru_req_msg.py — 按 msgId 列表统计 request_log（全量 + 最近窗口）。

用法：py-run run/luru_req_msg.py 10799,9133,11150 [window_min=120]
判据：每个 id 给「全量次数 / 首末时刻 / 窗口内次数」，未出现打 0。
为什么：k234 只能按 id 升序取最早 N 条；luru_req_tail 只看最近 N 条 —— 这里要「某个 msgId 历史上发过没有」。
"""
import io
import os
import sqlite3
import sys
import time

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

DB = "D:/Mau/WorkSpace/azupro/raw/azupro/raw/external/LurukaPS-src/LurukaPS-main/data/azur.sqlite"


def fmt(ms):
    return time.strftime("%m-%d %H:%M:%S", time.localtime(ms / 1000.0)) if ms else "-"


def main(argv):
    if len(argv) < 2:
        print("usage: luru_req_msg.py <id,id,...> [window_min=120]")
        return 2
    ids = [int(x) for x in argv[1].split(",") if x.strip().isdigit()]
    win = int(argv[2]) if len(argv) > 2 and argv[2].isdigit() else 120
    con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    cur = con.cursor()
    cur.execute("select max(created_at) from request_log")
    mx = cur.fetchone()[0] or 0
    since = mx - win * 60 * 1000
    print("db=%s window=%dmin since=%s" % (os.path.basename(DB), win, fmt(since)))
    print("%-7s %-6s %-20s %-20s %-6s %-6s" % ("msgId", "total", "first", "last", "win", "status"))
    for mid in ids:
        cur.execute("select count(*), min(created_at), max(created_at) from request_log where message_id=?", (mid,))
        total, mn, mxl = cur.fetchone()
        cur.execute("select count(*) from request_log where message_id=? and created_at>=?", (mid, since))
        w = cur.fetchone()[0]
        cur.execute("select status, count(*) from request_log where message_id=? group by status", (mid,))
        st = ",".join("%s:%d" % (s, c) for s, c in cur.fetchall()) or "-"
        print("%-7d %-6d %-20s %-20s %-6d %-6s" % (mid, total, fmt(mn), fmt(mxl), w, st))
    con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
