# -*- coding: utf-8 -*-
"""扫 dump.cs：与「家园 × 外观/服装/模型」相关的类与方法。"""
import re, io

P = r"D:\Mau\WorkSpace\azupro\raw\azupro\raw\external\il2cppdumper\dump.cs"

cls_re = re.compile(r"^(public |internal |private )?(sealed )?(abstract )?(class|struct|enum|interface) (\S+)")
mem_re = re.compile(r"^\s{4,8}(public |private |protected |internal )")

want_cls = re.compile(r"(Home.*(Cloth|Dress|Avatar|Skin|Model|Look)|(Cloth|Dress|Avatar|Skin|Look).*Home)", re.I)
want_mem = re.compile(r"(Cloth|Dress|Skin|Avatar|Look)", re.I)

cur = None
hits_cls = []
hits_mem = []
home_ns = []

with io.open(P, encoding="utf-8", errors="replace") as f:
    for i, line in enumerate(f, 1):
        s = line.rstrip("\n")
        if s.startswith("// Namespace:"):
            ns = s.split(":", 1)[1].strip()
            continue
        m = cls_re.match(s)
        if m:
            cur = m.group(5)
            if want_cls.search(cur or ""):
                hits_cls.append((i, ns, s.strip()[:160]))
            continue
        if i % 1 == 0:
            pass
        if want_mem.search(s) and ("Home" in s or "home" in (cur or "")):
            hits_mem.append((i, cur, s.strip()[:160]))

print("=== 类名命中（Home×外观）", len(hits_cls))
for t in hits_cls[:80]:
    print(t[0], "|", t[1], "|", t[2])
print("=== 方法/字段命中（Home 上下文）", len(hits_mem))
for t in hits_mem[:80]:
    print(t[0], "|", t[1], "|", t[2])
