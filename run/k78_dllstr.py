# -*- coding: utf-8 -*-
"""k78_dllstr：在 agent 产物里搜特征串，判断 pbmeta 实现版本（pbmeta_text vs pbmeta3_text）。

判据：
  - 含 `first_miss_at=` 或 ` tag=`+` req=` → pbmeta3_text（indexer 路线）
  - 含 `pbmeta step5 count` / `pbmeta step3 metatype` → pbmeta_text（GetFields 路线）
用法：k78_dllstr.py <dll> [dll2 ...]
"""
import os
import sys

NEEDLES = {
    "pbmeta3:first_miss_at": b"first_miss_at=",
    "pbmeta3:tag_fmt": b" tag=",
    "pbmeta3:req_fmt": b" req=",
    "pbmeta_text:step5": b"pbmeta step5",
    "pbmeta_text:step3": b"pbmeta step3",
    "tf_json:fields": b"\"fields\":[",
}


def scan(p):
    with open(p, "rb") as f:
        data = f.read()
    out = []
    for name, n in NEEDLES.items():
        out.append("%s=%d" % (name, data.count(n)))
    print("%s | %d B | %s" % (os.path.basename(p), len(data), " ".join(out)))


for a in sys.argv[1:]:
    if os.path.exists(a):
        scan(a)
    else:
        print("MISSING|%s" % a)
