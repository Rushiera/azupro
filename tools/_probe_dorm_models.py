# -*- coding: utf-8 -*-
"""探针：home_dorm_scene 22 行 → spawner → unit → model 家族。"""
import json, sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

T = r"D:\Mau\WorkSpace\azupro\raw\azupro\tables\Tables"


def load(n):
    with open(rf"{T}\{n}.json", encoding="utf-8") as f:
        return json.load(f)


scenes = load("home_dorm_scene")
spawners = {r["id"]: r for r in load("world_spawner")}
units = {r["id"]: r for r in load("unit")}

print(f"{'hero':>7} {'spawner':>8} {'default':>8} {'pajama':>8}   models")
for r in scenes:
    hid = r.get("heroId")
    sp = r.get("heroSpawnerId")
    dp = r.get("heroDefaultPajamaSpawnerId")
    pj = r.get("heroPajamaSpawnerId")

    def model_of(spawner_id):
        try:
            s = spawners.get(int(spawner_id))
            if not s:
                return f"<no spawner {spawner_id}>"
            u = units.get(s.get("resourceId"))
            if not u:
                return f"spawner{s.get('resourceId')}-><no unit>"
            return str(u.get("model"))[:70]
        except Exception as e:
            return f"<err {e}>"

    print(f"{hid:>7} {str(sp):>8} {str(dp):>8} {str(pj):>8}")
    print(f"         spawn={model_of(sp)}")
    print(f"         def  ={model_of(dp)}")
    print(f"         pj   ={model_of(pj)}")
