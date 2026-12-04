# -*- coding: utf-8 -*-
"""k92：统计 bundle-index 的 node 名分布（判「表在哪」）。

用法：python k92_index_stat.py <nodes.json> [keyword]
"""
import collections
import json
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

path = sys.argv[1]
kw = sys.argv[2].lower() if len(sys.argv) > 2 else None

with open(path, "r", encoding="utf-8") as fh:
    data = json.load(fh)

print("bundles=%d nodes=%d decoded=%.2f GB"
      % (data["files"], data["nodes"], data["decoded_bytes"] / 1024 ** 3))

suffix = collections.Counter()
prefix = collections.Counter()
big = []
for b in data["bundles"]:
    for n in b["nodes"]:
        name = n["name"]
        _, _, ext = name.rpartition(".")
        suffix[ext.lower()] += 1
        prefix[name.split("-")[0]] += 1
        if n["size"] >= 1 << 20:
            big.append((n["size"], name, b["bundle"]))

print("suffix top:", suffix.most_common(12))
print("prefix top:", prefix.most_common(8))
print("最大 8 个 node:")
for size, name, bundle in sorted(big, reverse=True)[:8]:
    print("   %10d  %-60s  %s" % (size, name[:60], bundle))

if kw:
    hits = [(n["size"], n["name"], b["bundle"]) for b in data["bundles"]
            for n in b["nodes"] if kw in n["name"].lower()]
    print("keyword %r hits = %d" % (kw, len(hits)))
    for size, name, bundle in sorted(hits, reverse=True)[:12]:
        print("   %10d  %-60s  %s" % (size, name[:60], bundle))
