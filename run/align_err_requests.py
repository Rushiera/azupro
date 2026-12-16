# -*- coding: utf-8 -*-
"""align_err_requests.py — 把 MJLog 错误行按时间对到 LurukaPS 的 request_log。

为什么：A 类未修项要「报错那一刻客户端发了什么请求」。MJLog 给时刻与消息，
request_log 给 (msgId, status, created_at)。两者按 ±N 秒对齐即可反查协议。

用法：
  py align_err_requests.py [--err <jsonl>] [--db <azur.sqlite>] [--window 30] [--out <txt>] [--limit 200]

判据：
  1. 每条错误给「窗口内请求序列」与「时间最近的一条请求」——最近那条通常就是触发者。
  2. 窗口内 0 请求 ⇒ 该错误不来自服务端往返（纯客户端或异步回调）。
  3. `status != ok` 的请求标 `!`。
"""
import io
import json
import os
import sqlite3
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ERR = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\logprobe\mjlog_err.jsonl"
DB = r"D:\Mau\WorkSpace\azupro\raw\azupro\raw\external\LurukaPS-src\LurukaPS-main\data\azur.sqlite"
WINDOW = 30
OUT = None
LIMIT = 200


def main(argv):
    global ERR, DB, WINDOW, OUT, LIMIT
    i = 1
    while i < len(argv):
        a = argv[i]
        if a == "--err" and i + 1 < len(argv):
            ERR = argv[i + 1]; i += 2
        elif a == "--db" and i + 1 < len(argv):
            DB = argv[i + 1]; i += 2
        elif a == "--window" and i + 1 < len(argv):
            WINDOW = int(argv[i + 1]); i += 2
        elif a == "--out" and i + 1 < len(argv):
            OUT = argv[i + 1]; i += 2
        elif a == "--limit" and i + 1 < len(argv):
            LIMIT = int(argv[i + 1]); i += 2
        else:
            i += 1

    if not os.path.exists(ERR):
        print("NO_ERR_FILE|%s" % ERR)
        return 0
    if not os.path.exists(DB):
        print("NO_DB|%s" % DB)
        return 2

    rows = []
    for line in io.open(ERR, encoding="utf-8"):
        try:
            r = json.loads(line)
        except Exception:
            continue
        rows.append(r)
    rows = rows[-LIMIT:]

    con = sqlite3.connect("file:%s?mode=ro" % DB.replace("\\", "/"), uri=True)
    cur = con.cursor()
    w = WINDOW * 1000

    out = []
    out.append("=== err=%s · 条数 %d · 窗口 ±%ds · db=%s ==="
               % (os.path.basename(ERR), len(rows), WINDOW, os.path.basename(DB)))
    out.append("")
    out.append("| # | 时刻 | 级别 | 消息 | 窗口内请求 | 最近请求 |")
    out.append("|--:|:--|:--|:--|:--|:--|")
    zero = 0
    for idx, r in enumerate(rows, 1):
        ts = int(r.get("epoch_ms") or 0)
        msg = (r.get("msg") or "")[:110].replace("|", "/")
        seq = []
        nearest = "-"
        if ts:
            q = cur.execute(
                'select message_id, status, created_at from request_log '
                'where created_at between ? and ? order by created_at', (ts - w, ts + w))
            for mid, st, ct in q.fetchall():
                mark = "" if st == "ok" else "!"
                seq.append("%s%s" % (mid, mark))
                if nearest == "-" or abs(ct - ts) < abs(int(nearest.split("@")[1]) - ts):
                    nearest = "%s@%d" % (mid, ct)
        if not seq:
            zero += 1
        out.append("| %d | %s | %s | %s | %s | %s |"
                   % (idx, r.get("ts"), r.get("level"), msg,
                      ",".join(seq[:24]) if seq else "（无）", nearest))

    out.append("")
    out.append("> 判读：窗口内 0 请求 %d/%d ⇒ 这些错误不来自服务端往返（纯客户端 / 异步回调 / 本地资源）。"
               % (zero, len(rows)))
    out.append("> `!` = status 非 ok。最近请求通常就是触发者；拿它的 msgId 去 `docs/coverage.json` 查协议名。")
    text = "\n".join(out)
    if OUT:
        io.open(OUT, "w", encoding="utf-8", newline="\n").write(text + "\n")
        print("out=%s rows=%d zero_window=%d" % (OUT, len(rows), zero))
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
