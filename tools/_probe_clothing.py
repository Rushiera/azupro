# -*- coding: utf-8 -*-
"""临时探针：统计 hero_clothing 每角色套数 + hero 表结构。"""
import json, sys, collections

T = r"D:\Mau\WorkSpace\azupro\raw\azupro\tables\Tables"

def load(n):
    with open(rf"{T}\{n}.json", encoding="utf-8") as f:
        return json.load(f)

hc = load("hero_clothing")
print("hero_clothing rows =", len(hc))
print("keys =", list(hc[0].keys())[:12])

by = collections.defaultdict(list)
for r in hc:
    by[r.get("hero")].append(r)

print("distinct hero =", len(by))
multi = {h: v for h, v in by.items() if len(v) > 1}
print("hero with >1 clothing =", len(multi))
for h, v in sorted(multi.items()):
    print(f"  hero {h}: " + " | ".join(
        f"cid={r['clothingid']} ord={r.get('order')} unit={r.get('unitId')} rar={r.get('rarity')} unlock={r.get('isUnlock')}"
        for r in sorted(v, key=lambda x: x.get("order") or 0)))

hero = load("hero")
print("hero rows =", len(hero))
print("hero keys =", list(hero[0].keys()))
print("hero sample =", json.dumps(hero[0], ensure_ascii=False)[:600])
