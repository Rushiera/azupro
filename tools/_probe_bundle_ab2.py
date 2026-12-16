# -*- coding: utf-8 -*-
"""按 ab 名过滤 bundle 清单（playableconfig / aniname / 101029 / 101019 / 101019_t1）。"""
import io, json, re, sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

P = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\bundle_names.jsonl"
pat = re.compile(r"(playableconfig|aniname|animator|101029|101019)", re.I)

rows = []
with io.open(P, encoding="utf-8") as f:
    for line in f:
        line = line.strip()
        if line:
            try:
                rows.append(json.loads(line))
            except Exception:
                pass

hits = [r for r in rows if pat.search(str(r.get("ab") or ""))]
print("rows=", len(rows), "hits=", len(hits))
for r in hits[:120]:
    print(f"{r.get('file')} | ab={r.get('ab')} | size={r.get('size')} | matched={r.get('matched')}")
