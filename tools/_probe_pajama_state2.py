# -*- coding: utf-8 -*-
"""定位 4000002 / 4000001 在 LurukaPS 存档里的所在字段。"""
import json, sqlite3, sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DB = r"D:\Mau\WorkSpace\azupro\raw\azupro\raw\external\LurukaPS-src\LurukaPS-main\data\azur.sqlite"
con = sqlite3.connect("file:%s?mode=ro" % DB.replace("\\", "/"), uri=True)
state = json.loads(con.execute("SELECT state FROM players LIMIT 1").fetchone()[0])


def walk(node, path=""):
    if isinstance(node, dict):
        for k, v in node.items():
            yield from walk(v, f"{path}.{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from walk(v, f"{path}[{i}]")
    else:
        yield path, node


hits = [(p, v) for p, v in walk(state) if str(v) in ("4000001", "4000002")]
print("=== 道具 id 命中 ===")
for p, v in hits[:20]:
    print(f"  {p} = {v}")

print("\n=== unlockedClothes ===")
print(json.dumps(state.get("unlockedClothes"), ensure_ascii=False)[:800])
print("\n=== unlockedHeroSkins ===")
print(json.dumps(state.get("unlockedHeroSkins"), ensure_ascii=False)[:800])

home = state.get("home") or {}
print("\n=== home keys ===", list(home.keys())[:20])
print("home.dorm =", json.dumps(home.get("dorm"), ensure_ascii=False)[:500])
print("home.builds 数量 =", len(home.get("builds") or []))
for b in (home.get("builds") or [])[:3]:
    print("  build:", {k: b.get(k) for k in ("guid", "id", "itemid", "dorm") if k in b})
