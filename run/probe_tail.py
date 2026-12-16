# -*- coding: utf-8 -*-
"""探针日志尾部：打印最近 N 条请求（t / method / path / body 前 240 字符）。"""
import json
import sys

PATH = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\probe_requests.jsonl"
n = int(sys.argv[1]) if len(sys.argv) > 1 else 25

rows = []
with open(PATH, "r", encoding="utf-8") as f:
    for line in f:
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except Exception:
            pass

def safe(s):
    return str(s).encode("ascii", "replace").decode("ascii")


for r in rows[-n:]:
    body = (r.get("body_head") or "").replace("\n", " ")
    print("%s %-5s %-70s %s" % (safe(r.get("t")), safe(r.get("method")), safe(r.get("path")), safe(body[:240])))
print("== total=%d" % len(rows))
