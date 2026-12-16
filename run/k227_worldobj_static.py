# -*- coding: utf-8 -*-
"""k227 —— 世界物件放置面静态取证（只用原版数据：tables/ 3217420 数据集，零游戏）。

回答三个问题：
  ① 布点数据在哪：`worldmap_<cityId>`（客户端表类 `TDWorldmapTable`，PREFIX="worldmap_"）
  ② 每行什么条件可见：`appearCond` / `disappearCond` / `initStatus` / `interactOptions`
  ③ spawnerId → `world_spawner` 是什么物件（type/basicType/objectType/interactOps）

用法：py-run workspace:azupro/raw/azupro/run/k227_worldobj_static.py [cityId ...]（默认 701 700）
"""
import collections
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RUN = os.path.dirname(os.path.abspath(__file__))
TAB = os.path.abspath(os.path.join(RUN, "..", "tables", "Tables"))


def load(name):
    p = os.path.join(TAB, name + ".json")
    if not os.path.exists(p):
        return []
    return json.load(open(p, encoding="utf-8"))


def keys_of(cond):
    """appearCond 形如 '2007#106001' / '2007#106001|2008#1' → 抽出 类型#id 对。"""
    return re.findall(r"(\d+)#([\d,]+)", cond or "")


cities = [int(x) for x in sys.argv[1:]] or [701, 700]
spawners = {int(r["id"]): r for r in load("world_spawner") if "id" in r}
print("world_spawner=%d" % len(spawners))

for city in cities:
    rows = load("worldmap_%d" % city)
    print("\n=== worldmap_%d : %d 行 ===" % (city, len(rows)))
    if not rows:
        continue
    have_cond = [r for r in rows if (r.get("appearCond") or "").strip()]
    have_inter = [r for r in rows if (r.get("interactOptions") or "").strip()]
    have_dyn = [r for r in rows if (r.get("expandParams") or "").strip() or (r.get("expandId") or 0)]
    print("带 appearCond=%d / 带 interactOptions=%d / 带 expand=%d" % (len(have_cond), len(have_inter), len(have_dyn)))
    c = collections.Counter()
    for r in have_cond:
        for typ, ids in keys_of(r.get("appearCond")):
            for i in ids.split(","):
                c["%s#%s" % (typ, i)] += 1
    print("appearCond 条件项 top:", c.most_common(12))
    sp = collections.Counter(int(r.get("spawnerId") or 0) for r in rows)
    print("spawnerId top:", sp.most_common(8))
    types = collections.Counter()
    for sid, n in sp.items():
        s = spawners.get(sid)
        if s:
            types[(s.get("basicType"), s.get("objectType"), s.get("type"))] += n
        else:
            types[("missing", sid, 0)] += n
    print("spawner(basicType,objectType,type) 分布:", types.most_common(10))
    inter = collections.Counter()
    for r in have_inter:
        for tok in (r.get("interactOptions") or "").split("|"):
            if tok.strip():
                inter[tok.split("#")[0]] += 1
    print("interactOptions 类型 top:", inter.most_common(8))
    ex = [r for r in rows if (r.get("appearCond") or "").strip()][:3]
    for r in ex:
        print("  样例: id=%s pos=%s spawner=%s appearCond=%s interact=%s initStatus=%s"
              % (r.get("id"), r.get("position"), r.get("spawnerId"), r.get("appearCond"),
                 r.get("interactOptions"), r.get("initStatus")))
