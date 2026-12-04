# -*- coding: utf-8 -*-
"""看一个「含资源路径」的 raw 包结构：头 / 路径区 / 尾。

用法：py-run k113_raw_probe.py <file.r> [偏移] [长度]
"""
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res"
p = sys.argv[1]
if not os.path.isabs(p):
    p = os.path.join(BASE, "raw_streaming_package", p)
off = int(sys.argv[2]) if len(sys.argv) > 2 else 0
n = int(sys.argv[3]) if len(sys.argv) > 3 else 512

with open(p, "rb") as f:
    data = f.read()

print("file=%s size=%d" % (os.path.basename(p), len(data)), flush=True)


def show(start, length, label):
    seg = data[start:start + length]
    pr = "".join(chr(c) if 32 <= c < 127 else "." for c in seg)
    print("\n-- %s @%d (+%d) --\n%s" % (label, start, length, pr), flush=True)


show(0, min(600, len(data)), "head")
# 找所有可打印串（>=10）
import re
runs = [(m.start(), m.group()) for m in re.finditer(rb"[\x20-\x7e]{10,}", data)]
print("\nprintable runs (>=10) = %d" % len(runs), flush=True)
for at, s in runs[:25]:
    print("  @%-7d %r" % (at, s[:120]), flush=True)
if len(data) > 800:
    show(len(data) - 400, 400, "tail")
