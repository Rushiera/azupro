# -*- coding: utf-8 -*-
"""日志摘要：只打 "[时间][级别]" 开头的消息行，丢掉堆栈。

用法：py-run tail_messages.py <log> [n]
"""
import sys

path = sys.argv[1]
n = int(sys.argv[2]) if len(sys.argv) > 2 else 12
lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
msgs = [l for l in lines if l.startswith("[")]
for line in msgs[-n:]:
    print(line[:220])
print("== total_lines=%d msgs=%d" % (len(lines), len(msgs)))
