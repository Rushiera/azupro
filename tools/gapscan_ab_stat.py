"""汇总 gapscan_names_bulk 的 jsonl：命中数 / 按 needle / 错误 / 样例 ab 名。"""
import json
import sys
from collections import Counter

path = sys.argv[1]
total = 0
hit_rows = 0
errs = 0
per = Counter()
files = {}
samples = []
for line in open(path, encoding="utf-8"):
    try:
        r = json.loads(line)
    except Exception:
        continue
    total += 1
    if r.get("err"):
        errs += 1
    m = r.get("matched") or []
    if m:
        hit_rows += 1
        for nd in m:
            per[nd] += 1
            files.setdefault(nd, []).append(r.get("file"))
    if len(samples) < 3:
        samples.append("%s -> %s" % (r.get("file"), (r.get("ab") or "")[:90]))

print("total=%d hit_rows=%d errs=%d" % (total, hit_rows, errs))
for nd, n in per.most_common():
    print("  HIT %-42s x%d  %s" % (nd, n, files[nd][:3]))
print("-- samples --")
for s in samples:
    print("  " + s)
