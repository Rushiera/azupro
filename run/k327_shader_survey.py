# -*- coding: utf-8 -*-
"""Shader 面普查（第一轮）：从 bundle_names.jsonl 统计 Shader / ComputeShader / Material 分布。

用法：py-run k327_shader_survey.py [jsonl]
判据：出「含 Shader 对象的包数 / 总 Shader 对象数 / 去重包清单」三数。
"""
import json
import sys
import collections

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

J = sys.argv[1] if len(sys.argv) > 1 else r"D:\Mau\WorkSpace\azupro\raw\azupro\run\bundle_names.jsonl"

recs = []
with open(J, "r", encoding="utf-8") as f:
    for line in f:
        line = line.strip()
        if line:
            try:
                recs.append(json.loads(line))
            except Exception:
                pass

print("jsonl 行数 =", len(recs))

types_total = collections.Counter()
has_shader = []
has_cs = []
has_mat = []
for r in recs:
    t = r.get("types") or {}
    for k, v in t.items():
        types_total[k] += v
    if t.get("Shader"):
        has_shader.append(r)
    if t.get("ComputeShader"):
        has_cs.append(r)
    if t.get("Material"):
        has_mat.append(r)

print("\n== 全类型 Top 30（对象计数） ==")
for k, v in types_total.most_common(30):
    print("  %-28s %8d" % (k, v))

print("\n== Shader / ComputeShader / Material 覆盖 ==")
print("  含 Shader 的包        : %d 个 · Shader 对象合计 %d" % (len(has_shader), types_total.get("Shader", 0)))
print("  含 ComputeShader 的包 : %d 个 · 对象合计 %d" % (len(has_cs), types_total.get("ComputeShader", 0)))
print("  含 Material 的包      : %d 个 · 对象合计 %d" % (len(has_mat), types_total.get("Material", 0)))

has_shader.sort(key=lambda r: -r.get("size", 0))
print("\n== 含 Shader 的包（按体积 top 60） ==")
for r in has_shader[:60]:
    print("  %10d  sh=%-3d cs=%-3d mat=%-4d  %-58s  %s" % (
        r.get("size", 0), r["types"].get("Shader", 0), r["types"].get("ComputeShader", 0),
        r["types"].get("Material", 0), (r.get("ab") or "")[:58], r.get("file")))
