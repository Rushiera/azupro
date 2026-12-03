# -*- coding: utf-8 -*-
"""只读：递归文本搜索（含 node_modules），输出命中文件与行。"""
import os
import sys

ROOT = sys.argv[1]
NEEDLES = [n.lower() for n in sys.argv[2:]]

for root, dirs, files in os.walk(ROOT):
    for fn in files:
        p = os.path.join(root, fn)
        try:
            if os.path.getsize(p) > 8 * 1024 * 1024:
                continue
            with open(p, "r", encoding="utf-8", errors="ignore") as f:
                for i, ln in enumerate(f, 1):
                    low = ln.lower()
                    if any(n in low for n in NEEDLES):
                        print("%s:%d:%s" % (os.path.relpath(p, ROOT), i, ln.strip()[:300]))
        except Exception:
            pass
