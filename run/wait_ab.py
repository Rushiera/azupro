"""等 gate 日志出现 N 条 ab_data（或超时），打印进度与末事件。

用法：py-run workspace:azupro/raw/azupro/run/wait_ab.py <gate.jsonl> [目标条数=4] [超时秒=110]
"""
import json
import os
import sys
import time


def read(path):
    ab, last = [], None
    if not os.path.exists(path):
        return ab, last
    with open(path, encoding="utf-8", errors="replace") as f:
        for ln in f:
            try:
                r = json.loads(ln)
            except Exception:
                continue
            last = r
            if r.get("ev") == "ab_data":
                ab.append(r)
    return ab, last


def main(argv):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    path = argv[1]
    want = int(argv[2]) if len(argv) > 2 else 4
    tmo = float(argv[3]) if len(argv) > 3 else 110.0
    t0 = time.time()
    n = 0
    while time.time() - t0 < tmo:
        ab, last = read(path)
        if len(ab) != n:
            n = len(ab)
            print("%s ab_data=%d %s" % (time.strftime("%H:%M:%S"), n,
                                        ("ab=%s" % ab[-1].get("ab")) if ab else ""))
        if n >= want:
            break
        time.sleep(2.0)
    ab, last = read(path)
    print("RESULT|ab_data=%d|want=%d|elapsed=%.0fs" % (len(ab), want, time.time() - t0))
    if last is not None:
        print("末事件: %s %s" % (last.get("ev"), last.get("t")))
    for r in ab:
        print("  n=%s ab=%s data_head=%s t=%s" % (r.get("n"), r.get("ab"),
                                                  r.get("data_head"), r.get("t")))
    return 0 if len(ab) >= want else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
