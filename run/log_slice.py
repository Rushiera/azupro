# -*- coding: utf-8 -*-
"""日志切片：按时间戳区间打印消息行（丢堆栈），或按关键词打印上下文。

用法：
  py-run log_slice.py <log> --range <HH:MM:SS> <HH:MM:SS>
  py-run log_slice.py <log> --around <keyword> [before] [after]
"""
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

path = sys.argv[1]
mode = sys.argv[2] if len(sys.argv) > 2 else "--range"
lines = open(path, encoding="utf-8", errors="replace").read().splitlines()


def ts(line):
    return line[1:13] if line.startswith("[") else ""


if mode == "--range":
    t1, t2 = sys.argv[3], sys.argv[4]
    n = 0
    for ln in lines:
        s = ts(ln)
        if s and t1 <= s <= t2 and ln.startswith("["):
            print(ln[:200])
            n += 1
    print("== shown=%d total=%d" % (n, len(lines)))
else:
    kw = sys.argv[3]
    before = int(sys.argv[4]) if len(sys.argv) > 4 else 3
    after = int(sys.argv[5]) if len(sys.argv) > 5 else 20
    idx = [i for i, ln in enumerate(lines) if kw in ln]
    print("== hits=%d" % len(idx))
    for i in idx[:5]:
        lo, hi = max(0, i - before), min(len(lines), i + after)
        print("---- around line %d" % (i + 1))
        for ln in lines[lo:hi]:
            print(ln[:240])
