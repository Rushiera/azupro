# -*- coding: utf-8 -*-
"""k225 —— 按名字批量导出 proto message 定义（拼体前取字段号的唯一入口，不猜）。

用法：py-run workspace:azupro/raw/azupro/run/k225_proto_peek.py CSRepeatedUint32 WorldObj Position ...
"""
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

RUN = os.path.dirname(os.path.abspath(__file__))
PROTO_DIR = os.path.join(os.path.dirname(RUN), "raw", "external", "LurukaPS-src", "LurukaPS-main", "proto", "lua", "proto")

names = sys.argv[1:]
if not names:
    print("usage: k225_proto_peek.py <Message> [Message ...]")
    raise SystemExit(2)

srcs = {}
for fn in sorted(os.listdir(PROTO_DIR)):
    if fn.endswith(".proto"):
        srcs[fn] = open(os.path.join(PROTO_DIR, fn), encoding="utf-8", errors="replace").read()


def block_of(short):
    """返回第一个匹配 message 的完整块（按花括号配平）。"""
    pat = re.compile(r"message\s+%s\s*\{" % re.escape(short))
    for fn, src in srcs.items():
        m = pat.search(src)
        if not m:
            continue
        i = m.end() - 1
        depth = 0
        j = i
        while j < len(src):
            if src[j] == "{":
                depth += 1
            elif src[j] == "}":
                depth -= 1
                if depth == 0:
                    return fn, src[m.start():j + 1]
            j += 1
    return None, None


for n in names:
    fn, blk = block_of(n)
    print("=" * 78)
    if not blk:
        print("[MISS] %s" % n)
        continue
    print("[%s] %s" % (fn, n))
    print(blk)
