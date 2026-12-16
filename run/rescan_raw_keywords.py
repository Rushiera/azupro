# -*- coding: utf-8 -*-
"""定向重扫：raw 包里 >500 KB 的文件，XOR 0x40 后搜「表名 / MMap」关键词。

为什么要重扫：上一轮只用「UTF-8 日文」作判据判「raw 包里没有表」——**判据太弱**
（表文件头部是二进制索引，前 32–64 KB 无日文）。本轮补强判据：
  表名是 ASCII（`td_game` / `td_lang_common` / `Table` / `MMap` / `NewTable`），
  若某文件 XOR 后含这些词，它就是表数据候选。

用法：py-run rescan_raw_keywords.py [minKB]
判据：命中 `td_` / `Table` 且体积大 ⇒ 候选；再 peek 确认头部结构。
"""
import glob
import json
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res"
MIN = int(sys.argv[1] if len(sys.argv) > 1 else 500) * 1024
HEAD = 256 * 1024

KWS = [b"td_", b"TD_", b"Table", b"MMap", b"NewTable", b"table_data", b"rowOffset", b"LANG_COMMON"]
JP3 = re.compile(rb"[\xe3][\x81\x82\x83][\x80-\xbf]")

files = []
for pkg in ("raw_streaming_package", "raw_nostreaming_package", "raw_base_package", "static_package"):
    for p in glob.glob(os.path.join(ROOT, pkg, "*.r")):
        sz = os.path.getsize(p)
        if sz >= MIN:
            files.append((sz, pkg, p))
files.sort(reverse=True)
print("候选文件 %d 个（>= %d KB）" % (len(files), MIN // 1024), flush=True)

rows = []
for sz, pkg, p in files:
    with open(p, "rb") as f:
        b = f.read(HEAD)
    x = bytes(c ^ 0x40 for c in b)
    hits = {k.decode(): x.count(k) for k in KWS if x.count(k)}
    jp = len(JP3.findall(x))
    rows.append({"file": os.path.basename(p), "pkg": pkg, "size": sz, "jp": jp, "hits": hits})

hit_rows = [r for r in rows if r["hits"]]
print("有关键词命中的 %d 个" % len(hit_rows), flush=True)
for r in sorted(hit_rows, key=lambda r: -r["size"])[:25]:
    print("  %12d jp=%-5d %-22s %-24s %s" % (r["size"], r["jp"], r["pkg"], r["file"], r["hits"]), flush=True)

print("\n== 日文 top10（>500KB 里）==", flush=True)
for r in sorted(rows, key=lambda r: -r["jp"])[:10]:
    print("  %12d jp=%-6d %-22s %s" % (r["size"], r["jp"], r["pkg"], r["file"]), flush=True)

out = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\rescan_raw_keywords.json"
with open(out, "w", encoding="utf-8") as f:
    json.dump(rows, f, ensure_ascii=False, indent=1)
print("\nwritten", out, flush=True)
