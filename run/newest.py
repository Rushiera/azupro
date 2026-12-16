# -*- coding: utf-8 -*-
"""newest：列目录下最近修改的文件（判「另一个会话是否还活着」——只看文件面，不碰进程）。

用法
  py-run workspace:azupro/raw/azupro/run/newest.py <dir> [n=12] [withinMin=10]
判据
  输出按 mtime 倒序；`age` = 距现在多少秒。若最新的几条 age 都很小（<60 s），说明有人正在写；
  全部 age 都大于 withinMin*60，说明该面已经静默。
"""
import os
import sys
import time


def main(argv):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    if len(argv) < 2:
        print("usage: newest.py <dir> [n] [withinMin]")
        return 2
    root = argv[1]
    n = int(argv[2]) if len(argv) > 2 else 12
    within = float(argv[3]) if len(argv) > 3 else 10.0
    now = time.time()
    items = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in (".git", "node_modules", "target", "__pycache__")]
        for fn in filenames:
            p = os.path.join(dirpath, fn)
            try:
                m = os.path.getmtime(p)
                s = os.path.getsize(p)
            except OSError:
                continue
            items.append((m, p, s))
    items.sort(reverse=True)
    print("=== %s · 文件 %d · 最近 %d 条（within=%.0f min）===" % (root, len(items), n, within))
    shown = 0
    for m, p, s in items:
        age = now - m
        if age > within * 60:
            break
        print("%8.1fs  %9d  %s  %s" % (age, s, time.strftime("%H:%M:%S", time.localtime(m)),
                                       os.path.relpath(p, root)))
        shown += 1
        if shown >= n:
            break
    if shown == 0:
        print("（%.0f 分钟内无写入）" % within)
        if items:
            m, p, s = items[0]
            print("最新一条：%.1fs 前 · %s" % (now - m, os.path.relpath(p, root)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
