# -*- coding: utf-8 -*-
"""raw_streaming_package 扫描「XOR 0x40 编码后的 needle」（raw 文件整份 XOR 0x40）。

依据：FileStreamDecryption.ReadFileData = 读到 byte[] 后逐字节 ^0x40。
用法：py-run k133_xor_needle.py <start> <count> <needle1> [...]
"""
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res\raw_streaming_package"
OUT = r"D:\Mau\WorkSpace\azupro\raw\azupro\raw\bundle-index\xor_needle_hits.jsonl"
START, COUNT = int(sys.argv[1]), int(sys.argv[2])
PLAIN = [a.encode() for a in sys.argv[3:]] or [b"TDGameTable"]
NEEDLES = [(p, bytes(c ^ 0x40 for c in p)) for p in PLAIN]

files = sorted(f for f in os.listdir(BASE) if f.endswith(".r"))
sel = files[START:START + COUNT]


def scan(f):
    p = os.path.join(BASE, f)
    out = []
    with open(p, "rb") as fh:
        prev = b""
        while True:
            chunk = fh.read(8 << 20)
            if not chunk:
                break
            buf = prev + chunk
            for plain, nd in NEEDLES:
                i = buf.find(nd)
                while i >= 0:
                    out.append((plain.decode(), i))
                    i = buf.find(nd, i + 1)
            prev = buf[-64:]
    return f, os.path.getsize(p), out


t0, hits = time.time(), 0
with ThreadPoolExecutor(max_workers=8) as ex, open(OUT, "a", encoding="utf-8") as w:
    for f, size, out in ex.map(scan, sel):
        if out:
            hits += 1
            w.write(json.dumps({"file": f, "size": size, "hits": out[:10]}, ensure_ascii=False) + "\n")
            print("HIT %s %d %s" % (f, size, out[:3]), flush=True)
print("scanned=%d hits=%d %.1fs" % (len(sel), hits, time.time() - t0), flush=True)
