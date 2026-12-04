# -*- coding: utf-8 -*-
"""通用文本尾部读取：tailf.py <path> [tailN=40] [maxChars=300]

用途：MJLog / _index.md / jsonl 等大文件看尾部；UTF-8 + errors=replace（规避 GBK 崩）。
"""
import sys

# py-run 宿主 stdout 为 GBK：显式改 UTF-8 + replace，避免 ⇒ / 中文引号崩
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

p = sys.argv[1]
n = int(sys.argv[2]) if len(sys.argv) > 2 else 40
w = int(sys.argv[3]) if len(sys.argv) > 3 else 300
with open(p, "r", encoding="utf-8", errors="replace") as f:
    lines = f.readlines()
print("total_lines=%d" % len(lines))
start = max(1, len(lines) - n + 1)
for i in range(start - 1, len(lines)):
    print(i + 1, lines[i].rstrip()[:w])
