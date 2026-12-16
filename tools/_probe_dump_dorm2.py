# -*- coding: utf-8 -*-
"""扫 dump.cs：抓 HomeDorm 相关类块成员（任意缩进）。"""
import re, io

P = r"D:\Mau\WorkSpace\azupro\raw\azupro\raw\external\il2cppdumper\dump.cs"
OUT = r"D:\Mau\WorkSpace\azupro\raw\azupro\tools\_out_dorm2.txt"

cls_re = re.compile(r"^(public |internal |private )?(sealed )?(abstract )?(class|struct|enum|interface) (\S+)")
target = re.compile(r"^HomeDorm(Manager|Role\w*|Dress\w*|Cloth\w*)$")

cur = None
ns = ""
buf = []
sections = []

with io.open(P, encoding="utf-8", errors="replace") as f:
    for i, line in enumerate(f, 1):
        s = line.rstrip("\n")
        if s.startswith("// Namespace:"):
            ns = s.split(":", 1)[1].strip()
            continue
        m = cls_re.match(s)
        if m:
            cur = m.group(5)
            header = f"\n===== [{ns}] {s.strip()[:160]}  @line {i}"
            sections.append(header)
            continue
        if cur and target.match(cur) and s.strip():
            sections.append(f"{i} | {s.strip()[:200]}")

with io.open(OUT, "w", encoding="utf-8") as o:
    o.write("\n".join(sections))
print("lines out =", len(sections))
