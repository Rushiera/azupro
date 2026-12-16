# -*- coding: utf-8 -*-
"""按形态筛 metadata stringLiteral：找「表资源路径」类字符串。

用法：py-run k101_strlit_paths.py [filter]
filter 缺省 = 'table'；只打印「含 / 或 .bytes/.csv/.json 后缀」的命中。
"""
import json
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

P = r"D:\Mau\WorkSpace\azupro\raw\azupro\raw\external\il2cppdumper\stringliteral.json"
kw = (sys.argv[1] if len(sys.argv) > 1 else "table").lower()

with open(P, "r", encoding="utf-8") as f:
    data = json.load(f)


def norm(data):
    out = []
    if isinstance(data, list):
        for i, v in enumerate(data):
            if isinstance(v, dict):
                v = v.get("value") or v.get("string") or ""
            out.append((str(v.get("index", i) if isinstance(v, dict) else i), v))
    elif isinstance(data, dict):
        for k, v in data.items():
            if isinstance(v, dict):
                v = v.get("value") or v.get("string") or ""
            out.append((k, v))
    return [(i, s) for i, s in out if isinstance(s, str)]


items = norm(data)
sel = []
for i, s in items:
    low = s.lower()
    if kw not in low:
        continue
    if ("/" in s) or low.endswith((".bytes", ".csv", ".json", ".asset", ".txt")) or low.startswith(("ast_", "td")):
        sel.append((i, s))

print("kw=%r matched_paths=%d (of %d strings)" % (kw, len(sel), len(items)), flush=True)

# 按父目录聚合，便于看目录结构
dirs = {}
for i, s in sel:
    d = s.rsplit("/", 1)[0] if "/" in s else "(root)"
    dirs.setdefault(d, []).append(s)

print("\n-- dirs --", flush=True)
for d, v in sorted(dirs.items(), key=lambda x: -len(x[1]))[:40]:
    print("  %-60s %d" % (d[:60], len(v)), flush=True)

print("\n-- samples --", flush=True)
for i, s in sel[:200]:
    print("  [%s] %r" % (i, s[:150]), flush=True)
