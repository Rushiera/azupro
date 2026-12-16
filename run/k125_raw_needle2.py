# -*- coding: utf-8 -*-
"""raw_streaming_package 全内容 needle 扫描（needle 由参数给，分片可续）。

用法：py-run k125_raw_needle2.py <start> <count> <needle1> [needle2 ...]
产物：raw/bundle-index/needle2_hits.jsonl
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
OUT = r"D:\Mau\WorkSpace\azupro\raw\azupro\raw\bundle-index\needle2_hits.jsonl"

START = int(sys.argv[1])
COUNT = int(sys.argv[2])
NEEDLES = [a.encode() for a in sys.argv[3:]] or [b"TDGame"]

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
            for nd in NEEDLES:
                i = buf.find(nd)
                while i >= 0:
                    out.append((nd.decode(), i, buf[max(0, i - 30):i + 60]))
                    i = buf.find(nd, i + 1)
            prev = buf[-64:]
    return f, os.path.getsize(p), out


t0, hits = time.time(), 0
with ThreadPoolExecutor(max_workers=8) as ex, open(OUT, "a", encoding="utf-8") as w:
    for f, size, out in ex.map(scan, sel):
        if out:
            hits += 1
            w.write(json.dumps({"file": f, "size": size, "hits": [{"nd": n, "at": a, "ctx": c.decode("latin-1")} for n, a, c in out[:10]]}, ensure_ascii=False) + "\n")
            print("HIT %s %d %s" % (f, size, out[0][0]), flush=True)
print("scanned=%d hits=%d %.1fs needles=%r" % (len(sel), hits, time.time() - t0, NEEDLES), flush=True)
