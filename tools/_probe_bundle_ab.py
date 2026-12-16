# -*- coding: utf-8 -*-
"""看 bundle_names.jsonl：ab 名清单 + 命中 101029/101019 的条目全貌。"""
import io, json, sys, collections

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

P = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\bundle_names.jsonl"
rows = []
with io.open(P, encoding="utf-8") as f:
    for line in f:
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except Exception:
            pass

print("rows =", len(rows))
abs_ = collections.Counter(r.get("ab") for r in rows)
print("distinct ab =", len(abs_))
for n, c in abs_.most_common(60):
    print(f"  {c:3d}  {n}")

print("\n=== 命中 101029 / 101019 的条目（前 40）===")
k = 0
for r in rows:
    m = r.get("matched") or []
    if any(("101029" in x) or ("101019" in x) for x in m):
        print(f"{r.get('file')}  ab={r.get('ab')}  size={r.get('size')}  matched={m}")
        k += 1
        if k >= 40:
            break
