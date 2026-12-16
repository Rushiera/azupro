# -*- coding: utf-8 -*-
"""shader_census.json 分析汇总（小输出）：keyword/属性并集、top 榜、自定义编辑器。"""
import json
import os
import sys
import collections

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

RUN = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(RUN, "shader_census.json"), "r", encoding="utf-8") as f:
    doc = json.load(f)

shaders = doc["shaders"]
names = {}
for s in shaders:
    names.setdefault(s["name"], s)

print("shader 对象 %d · 去重名 %d" % (len(shaders), len(names)))

kw_sh = collections.Counter()
kw_tot = collections.Counter()
props = collections.Counter()
for s in names.values():
    for k in set(s["kw"]):
        kw_sh[k] += 1
    for k in s["kw"]:
        kw_tot[k] += 1
    for p in s["props"]:
        if p["n"]:
            props[p["n"]] += 1

print("\n== 关键字：去重 %d · 出现 shader 数 top 25 ==" % len(kw_sh))
for k, v in kw_sh.most_common(25):
    print("  %4d  %s" % (v, k))
print("\n== 属性名：去重 %d · 出现在多少 shader top 25 ==" % len(props))
for k, v in props.most_common(25):
    print("  %4d  %s" % (v, k))

ed = collections.Counter(s["custom_editor"] for s in names.values() if s["custom_editor"])
print("\n== custom editor（非空 %d 种） ==" % len(ed))
for k, v in ed.most_common(15):
    print("  %4d  %s" % (v, k))

fb = [(s["name"], s["fallback"]) for s in names.values() if s["fallback"]]
print("\n有 fallback 的 shader: %d；例：%s" % (len(fb), fb[:5]))

baked = collections.Counter(s.get("baked") for s in names.values())
print("baked 分布:", dict(baked))

# 无属性/shader
nop = [s["name"] for s in names.values() if s["n_props"] == 0]
print("零属性 shader: %d %s" % (len(nop), nop[:10]))
