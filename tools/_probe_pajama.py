# -*- coding: utf-8 -*-
"""探针：HomeDormStore 全成员 + LurukaPS 源码里 pajama/睡衣 命中。"""
import io, os, re

P = r"D:\Mau\WorkSpace\azupro\raw\azupro\raw\external\il2cppdumper\dump.cs"
OUT = r"D:\Mau\WorkSpace\azupro\raw\azupro\tools\_out_pajama.txt"
LURU = r"D:\Mau\WorkSpace\azupro\raw\azupro\raw\external\LurukaPS-src\LurukaPS-main"

cls_re = re.compile(r"^(public |internal |private )?(sealed )?(abstract )?(class|struct|enum|interface) (\S+)")
target = re.compile(r"^HomeDorm(Store|Role)$")

lines = []
cur = None
keep = False
with io.open(P, encoding="utf-8", errors="replace") as f:
    for i, line in enumerate(f, 1):
        s = line.rstrip("\n")
        m = cls_re.match(s)
        if m:
            cur = m.group(5)
            keep = bool(target.match(cur or ""))
            if keep:
                lines.append(f"\n===== class {cur} @line {i}: {s.strip()[:160]}")
            continue
        if keep and s.strip():
            lines.append(f"{i} | {s.strip()[:200]}")

lines.append("\n\n===== LurukaPS 源码 pajama / dorm 命中 =====")
pat = re.compile(r"(pajama|dorm)", re.I)
cnt = 0
for root, dirs, files in os.walk(LURU):
    dirs[:] = [d for d in dirs if d not in ("node_modules", ".git")]
    for fn in files:
        if not fn.endswith((".js", ".mjs", ".json", ".proto", ".md")):
            continue
        p = os.path.join(root, fn)
        try:
            with io.open(p, encoding="utf-8", errors="replace") as f:
                for i, line in enumerate(f, 1):
                    if pat.search(line) and ("pajama" in line.lower()):
                        lines.append(f"{os.path.relpath(p, LURU)}:{i}: {line.strip()[:170]}")
                        cnt += 1
                        if cnt > 150:
                            break
        except Exception:
            pass
        if cnt > 150:
            break
    if cnt > 150:
        break

with io.open(OUT, "w", encoding="utf-8") as o:
    o.write("\n".join(lines))
print("dormstore lines", len(lines), "pajama hits", cnt)
