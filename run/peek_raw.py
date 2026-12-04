# -*- coding: utf-8 -*-
"""dump raw file 解码后的开头（XOR 0x40），判断它是什么文件。

用法：py-run peek_raw.py raw_nostreaming_package/lnaouhcrtfyvrxhu7uhdda.r [maxKB]
判据：能认出格式（lua/json/xml/csv/二进制）与内容主题。
"""
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res"
rel = sys.argv[1]
n = int(sys.argv[2]) if len(sys.argv) > 2 else 2

p = os.path.join(ROOT, rel.replace("/", os.sep))
raw = open(p, "rb").read()
print("file=%s size=%d" % (rel, len(raw)))
x = bytes(c ^ 0x40 for c in raw)
head = x[: n * 1024]
try:
    txt = head.decode("utf-8")
    print("---- utf-8 head (%d KB) ----" % n)
    print(txt)
except UnicodeDecodeError:
    print("---- not utf-8; hex head ----")
    print(head[:512].hex())
    # 尝试 latin-1 展示
    print("".join(chr(c) if 32 <= c < 127 else "." for c in head[:1024]))
