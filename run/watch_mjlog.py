# -*- coding: utf-8 -*-
"""watch_mjlog.py — 常驻只读采集器：跟最新 MJLog，抓「错误行 + 前 N 行 + 其栈」落 jsonl。

为什么：A 类未修项（怪物组 / 家园宿舍 / PVP 排行 / EEP / 配饰 / Lua UInt64）都要
「报错那一刻在做什么」。事后翻 150 MB 日志只能拿到消息，拿不到上下文与时间对齐。

纪律（写死在代码里）：
  1. 只读 —— 不写游戏目录、不改游戏进程、不注入、不抢前台。
  2. 增量 —— 每个文件记 byte offset（状态文件），重启不重读。
  3. 只看最新 3 个文件，轮询间隔默认 3 s。
  4. 输出一条一行 JSON（UTF-8）：file/ts/epoch_ms/level/msg/context[]。
  5. 异常不退出（写 stderr 一行，继续跑）—— 它要在她玩的时候一直活着。

🔴 本文件**不用正则**（手工解析）：上一版正则里的 \d 被写入层多转义一层，
   导致 FNAME 永不匹配、epoch_ms 恒 0、时间对账全落空。手工 split 无此风险。

用法：
  py watch_mjlog.py --dir <Log 目录> --out <err.jsonl> [--interval 3] [--context 4] [--levels Error]
事后：run/align_err_requests.py --out <txt>
"""
import datetime
import glob
import json
import os
import sys
import time

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def arg(name, default=None):
    if name in sys.argv:
        i = sys.argv.index(name)
        if i + 1 < len(sys.argv):
            return sys.argv[i + 1]
    return default


LOG_DIR = arg("--dir") or "D:/SteamLibrary/Game/YostarGames/AZUPRO_JP/PersistentDataPath/Log"
OUT = arg("--out") or "D:/Mau/WorkSpace/azupro/raw/azupro/run/logprobe/mjlog_err.jsonl"
INTERVAL = float(arg("--interval") or 3)
CONTEXT = int(arg("--context") or 4)
LEVELS = set((arg("--levels") or "Error").split(","))
STATE = OUT + ".state.json"


def parse_head(s):
    """'[HH:MM:SS.mmm][tid][Level]-...' -> (hh, mm, ss, ms, level) | None"""
    if not s.startswith("["):
        return None
    i = s.find("]")
    if i < 0:
        return None
    t = s[1:i]
    p = t.split(":")
    if len(p) != 3 or "." not in p[2]:
        return None
    try:
        hh, mm = int(p[0]), int(p[1])
        sec, ms_s = p[2].split(".", 1)
        ss, ms = int(sec), int(ms_s)
    except ValueError:
        return None
    rest = s[i + 1:]
    if not rest.startswith("["):
        return None
    j = rest.find("]")
    if j < 0:
        return None
    rest2 = rest[j + 1:]
    if not rest2.startswith("["):
        return None
    k = rest2.find("]")
    if k < 0:
        return None
    return (hh, mm, ss, ms, rest2[1:k])


def parse_fname(name):
    """'MJLog_YYYY_MMDD_HHMM_SS.log' -> datetime | None"""
    if not name.startswith("MJLog_"):
        return None
    p = name[len("MJLog_"):].split("_")
    if len(p) < 4:
        return None
    try:
        return datetime.datetime(
            int(p[0]), int(p[1][0:2]), int(p[1][2:4]),
            int(p[2][0:2]), int(p[2][2:4]), int(p[3].split(".")[0][0:2]))
    except (ValueError, IndexError):
        return None


def epoch_ms(basename, hh, mm, ss, ms, mtime_dt):
    """以文件最后写入日期为锚：行内时刻若比 mtime 晚 2h 以上 ⇒ 属于前一天（长日志跨天）。"""
    if parse_fname(basename) is None:
        return 0
    d = mtime_dt.date()
    cand = datetime.datetime(d.year, d.month, d.day, hh, mm, ss)
    if cand > mtime_dt + datetime.timedelta(hours=2):
        cand -= datetime.timedelta(days=1)
    try:
        return int(cand.timestamp() * 1000) + ms
    except (OSError, ValueError):
        return 0


def load_state():
    try:
        with open(STATE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_state(st):
    try:
        os.makedirs(os.path.dirname(STATE), exist_ok=True)
        with open(STATE, "w", encoding="utf-8") as f:
            json.dump(st, f)
    except Exception as e:
        sys.stderr.write("state_save_fail %s\n" % type(e).__name__)
        sys.stderr.flush()


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    state = load_state()
    seen = 0
    sys.stdout.write("WATCH dir=%s out=%s interval=%.1fs levels=%s\n"
                     % (LOG_DIR, OUT, INTERVAL, ",".join(sorted(LEVELS))))
    sys.stdout.flush()
    while True:
        try:
            files = sorted(glob.glob(os.path.join(LOG_DIR, "MJLog_*.log")))[-3:]
            with open(OUT, "a", encoding="utf-8", newline="\n") as fo:
                changed = False
                for path in files:
                    base_name = os.path.basename(path)
                    try:
                        size = os.path.getsize(path)
                        mt = datetime.datetime.fromtimestamp(os.path.getmtime(path))
                    except OSError:
                        continue
                    off = int(state.get(base_name, 0))
                    if size < off:
                        off = 0
                    if size == off:
                        continue
                    with open(path, "rb") as fh:
                        fh.seek(off)
                        raw = fh.read()
                    state[base_name] = off + len(raw)
                    changed = True
                    ring = []
                    collecting = None
                    for s in raw.decode("utf-8", "replace").splitlines():
                        if collecting is not None:
                            collecting["context"].append(s[:400])
                            if not s.strip() or len(collecting["context"]) > 40:
                                fo.write(json.dumps(collecting, ensure_ascii=False) + "\n")
                                seen += 1
                                collecting = None
                            continue
                        h = parse_head(s)
                        if h and h[4] in LEVELS:
                            collecting = {
                                "file": base_name,
                                "ts": "%02d:%02d:%02d.%03d" % (h[0], h[1], h[2], h[3]),
                                "epoch_ms": epoch_ms(base_name, h[0], h[1], h[2], h[3], mt),
                                "level": h[4],
                                "msg": s[:400],
                                "context": list(ring),
                            }
                            continue
                        ring.append(s[:400])
                        if len(ring) > CONTEXT:
                            ring.pop(0)
                    if collecting is not None and collecting.get("epoch_ms"):
                        fo.write(json.dumps(collecting, ensure_ascii=False) + "\n")
                        seen += 1
                if changed:
                    fo.flush()
                    save_state(state)
        except Exception as e:
            sys.stderr.write("ERR|%s|%s\n" % (type(e).__name__, str(e)[:160]))
            sys.stderr.flush()
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
