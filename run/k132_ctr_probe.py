# -*- coding: utf-8 -*-
"""探 raw_base 里「同头三件」（01 00 00 00 10 10 00 00 …）的结构。

用法：py-run k132_ctr_probe.py <文件名>
"""
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res\raw_base_package"
name = sys.argv[1]
p = os.path.join(BASE, name)
data = open(p, "rb").read()
print("file=%s size=%d" % (name, len(data)), flush=True)
print("head 64:", data[:64].hex(" "), flush=True)
for off in (16, 32, 48, 64, 0x1010, 0x1010 + 16):
    print("  @0x%X %s" % (off, data[off:off + 32].hex(" ")), flush=True)

# 找已知压缩魔数
magics = {b"\x28\xb5\x2f\xfd": "zstd", b"\x04\x22\x4d\x18": "lz4-frame", b"\x1f\x8b": "gzip",
          b"UnityFS": "UnityFS", b"AKPK": "AKPK", b"CRID": "CRID"}
for m, tag in magics.items():
    i = data.find(m)
    print("magic %-10s at %s" % (tag, i), flush=True)

# 尾部
print("tail 32:", data[-32:].hex(" "), flush=True)
# 统计前 1 MB 的零字节比例与熵粗略
head = data[:1 << 20]
zeros = head.count(0)
print("zeros_in_1MB=%d (%.2f)" % (zeros, zeros / len(head)), flush=True)
import math
from collections import Counter
c = Counter(head)
ent = -sum((v / len(head)) * math.log2(v / len(head)) for v in c.values())
print("entropy_first_1MB=%.2f bits/byte" % ent, flush=True)
