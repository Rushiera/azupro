# -*- coding: utf-8 -*-
"""raw_streaming_package 全内容 needle 扫描（分片可续、多线程）。

用法：py-run k114_needle_stream.py <start> <count>
判据：命中文件 + 偏移 + 上下文；写 raw/bundle-index/needle_hits.jsonl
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
OUT = r"D:\Mau\WorkSpace\azupro\raw\azupro\raw\bundle-index\needle_hits.jsonl"
NEEDLES = [b"Config/Table", b"table_data", b"Table/Battle", b"non_battle"]

START = int(sys.argv[1]) if len(sys.argv) > 1 else 0
COUNT = int(sys.argv[2]) if len(sys.argv) > 2 else 3000

files = sorted(f for f in os.listdir(BASE) if f.endswith(".r"))
sel = files[START:START + COUNT]


def scan(f):
    p = os.path.join(BASE, f)
    out = []
    size = os.path.getsize(p)
    with open(p, "rb") as fh:
        prev = b""
        while True:
            chunk = fh.read(4 << 20)
            if not chunk:
                break
            buf = prev + chunk
            for nd in NEEDLES:
                i = buf.find(nd)
                while i >= 0:
                    out.append((nd.decode(), i, buf[max(0, i - 40):i + 80]))
                    i = buf.find(nd, i + 1)
            prev = buf[-64:]
    return f, size, out


t0 = time.time()
hits = 0
with ThreadPoolExecutor(max_workers=8) as ex, open(OUT, "a", encoding="utf-8") as w:
    for f, size, out in ex.map(scan, sel):
        if out:
            hits += 1
            w.write(json.dumps({"file": f, "size": size, "hits": [
                {"nd": n, "at": a, "ctx": c.decode("latin-1")} for n, a, c in out[:20]]}, ensure_ascii=False) + "\n")
            print("HIT %s %d  %s" % (f, size, out[0][0]), flush=True)
print("scanned=%d hits=%d %.1fs (range %d..%d)" % (len(sel), hits, time.time() - t0, START, START + COUNT), flush=True)
