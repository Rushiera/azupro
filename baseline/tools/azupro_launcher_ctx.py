# -*- coding: utf-8 -*-
"""启动器主进程关键片段：api 域名上下文"""
import os, re

BASE = r"D:\Mau\WorkSpace\azupro\raw\azupro\baseline\asar"
targets = [
    r"out\main\index.js",
    r"out\main\constant-a9fc53dd.js",
    r"out\main\config-1bcf7a0b.js",
    r"out\main\index-8b10f6cc.js",
    r"out\main\index-cf0fb39f.js",
    r"shared\constant.ts",
    r"shared\types.ts",
]

for rel in targets:
    p = os.path.join(BASE, rel)
    if not os.path.exists(p):
        print("MISSING", rel)
        continue
    with open(p, "r", encoding="utf-8", errors="replace") as f:
        s = f.read()
    print("=" * 20, rel, len(s), "chars")
    if len(s) < 4000:
        print(s)
        continue
    # 打印命中行前后
    for kw in ("api-launcher", "yo-star", "aliyuncs", "aihelp", "azurpromilia.com", "http"):
        for m in re.finditer(re.escape(kw), s):
            a = max(0, m.start() - 260)
            b = min(len(s), m.end() + 260)
            print("---", kw, "@", m.start())
            print(s[a:b].replace("\n", "\\n"))
            break
