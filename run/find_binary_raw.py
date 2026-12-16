# -*- coding: utf-8 -*-
"""在 raw 包扫描结果里找「二进制/非文本」的大文件（table_data.bytes 候选）。

判据：
  - raw_* 的 .r 是 XOR 0x40 明文；配置类 json 的 asc 很高（>1000/32KB）
  - 若某文件 asc 很低 + 可打印率低 + 体量大 ⇒ 二进制（表数据 / 加密资源）
用法：py-run find_binary_raw.py
"""
import json
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

FILES = [
    r"D:\Mau\WorkSpace\azupro\raw\azupro\run\scan_raw_raw_nostreaming_package.jsonl",
    r"D:\Mau\WorkSpace\azupro\raw\azupro\run\scan_raw_raw_streaming_package.jsonl",
]

rows = []
for f in FILES:
    tag = "nostreaming" if "nostreaming" in f else "streaming"
    if not os.path.exists(f):
        continue
    with open(f, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            r["pkg"] = tag
            rows.append(r)

print("total rows=%d" % len(rows), flush=True)

print("\n== 二进制候选：asc < 40 且 size > 200 KB ==", flush=True)
cand = [r for r in rows if r["asc"] < 40 and r["size"] > 200 * 1024]
cand.sort(key=lambda r: -r["size"])
print("  命中 %d 个" % len(cand), flush=True)
for r in cand[:40]:
    print("   %12d  asc=%-5d pr=%.2f  %-22s %s" % (r["size"], r["asc"], r["pr"], r["pkg"], r["file"]), flush=True)

print("\n== 大文件 top20（不分类型）==", flush=True)
big = sorted(rows, key=lambda r: -r["size"])[:20]
for r in big:
    print("   %12d  asc=%-5d pr=%.2f  %-22s %s" % (r["size"], r["asc"], r["pr"], r["pkg"], r["file"]), flush=True)

print("\n== asc 分段统计 ==", flush=True)
for lo, hi in ((0, 5), (5, 50), (50, 200), (200, 1000), (1000, 10**9)):
    n = sum(1 for r in rows if lo <= r["asc"] < hi)
    print("   asc [%d,%d): %d" % (lo, hi, n), flush=True)
