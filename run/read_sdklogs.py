# -*- coding: utf-8 -*-
"""SDKLogs 目录 + 探针尾部（只读取证）"""
import os, json

BASE = r"C:\Users\e-hen\AppData\LocalLow\YostarJP\AzurPromiliaJP"
res = {"dirs": [], "files": []}
for name in ("SDKLogs", "TechSDKLogs", "TechCrashLogs"):
    d = os.path.join(BASE, name)
    res["dirs"].append({"name": name, "exists": os.path.isdir(d)})
    if os.path.isdir(d):
        for root, _, fns in os.walk(d):
            for fn in fns:
                p = os.path.join(root, fn)
                try:
                    res["files"].append({"p": p, "size": os.path.getsize(p)})
                except OSError:
                    pass
print(json.dumps(res, ensure_ascii=False, indent=1)[:4000])

# 最新 SDK 日志尾部
files = sorted(res["files"], key=lambda x: x["size"])
if files:
    p = files[-1]["p"]
    with open(p, "r", encoding="utf-8", errors="replace") as f:
        lines = f.readlines()
    print("=== tail", p, len(lines))
    for ln in lines[-80:]:
        print(ln.rstrip()[:400])
