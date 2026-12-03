# -*- coding: utf-8 -*-
"""列 LocalLow\\YostarJP\\AzurPromiliaJP 目录（找 SDK 日志）"""
import os, json

BASE = r"C:\Users\e-hen\AppData\LocalLow\YostarJP\AzurPromiliaJP"
out = []
for root, dirs, files in os.walk(BASE):
    depth = root[len(BASE):].count(os.sep)
    if depth > 3:
        dirs[:] = []
        continue
    for fn in files:
        p = os.path.join(root, fn)
        try:
            out.append({"p": os.path.relpath(p, BASE), "size": os.path.getsize(p)})
        except OSError:
            pass
print(json.dumps(sorted(out, key=lambda x: -x["size"])[:60], ensure_ascii=False, indent=1))
