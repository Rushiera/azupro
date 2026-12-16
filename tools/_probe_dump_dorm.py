# -*- coding: utf-8 -*-
"""扫 dump.cs：Dorm / DressUp / Clothing 类名 + HomeDormManager 全成员，落文件。"""
import re, io

P = r"D:\Mau\WorkSpace\azupro\raw\azupro\raw\external\il2cppdumper\dump.cs"
OUT = r"D:\Mau\WorkSpace\azupro\raw\azupro\tools\_out_dorm.txt"

cls_re = re.compile(r"^(public |internal |private )?(sealed )?(abstract )?(class|struct|enum|interface) (\S+)")
name_hit = re.compile(r"(Dorm|Dress|Clothing|Cloth)", re.I)

cur = None
cls_hits = []
members = []
dump_mgr = False

with io.open(P, encoding="utf-8", errors="replace") as f:
    for i, line in enumerate(f, 1):
        s = line.rstrip("\n")
        if s.startswith("// Namespace:"):
            ns = s.split(":", 1)[1].strip()
            continue
        m = cls_re.match(s)
        if m:
            cur = m.group(5)
            dump_mgr = (cur or "").startswith("HomeDorm")
            if name_hit.search(cur or ""):
                cls_hits.append((i, ns, s.strip()[:140]))
            continue
        if dump_mgr and s.startswith("    "):
            members.append((i, cur, s.strip()[:180]))

with io.open(OUT, "w", encoding="utf-8") as o:
    o.write(f"=== 类名命中 Dorm/Dress/Clothing : {len(cls_hits)}\n")
    for t in cls_hits:
        o.write(f"{t[0]} | {t[1]} | {t[2]}\n")
    o.write(f"\n=== HomeDorm* 成员 : {len(members)}\n")
    for t in members:
        o.write(f"{t[0]} | {t[1]} | {t[2]}\n")
print("done", len(cls_hits), len(members))
