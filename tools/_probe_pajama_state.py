# -*- coding: utf-8 -*-
"""读 LurukaPS 存档：睡衣装备状态 + 是否拥有睡衣道具。"""
import io, json, sqlite3, sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DB = r"D:\Mau\WorkSpace\azupro\raw\azupro\raw\external\LurukaPS-src\LurukaPS-main\data\azur.sqlite"
con = sqlite3.connect("file:%s?mode=ro" % DB.replace("\\", "/"), uri=True)
cols = [r[1] for r in con.execute("PRAGMA table_info(players)")]
print("players cols =", cols)
row = con.execute("SELECT * FROM players LIMIT 1").fetchone()
for k, v in zip(cols, row):
    if isinstance(v, (bytes, bytearray)):
        s = v.decode("utf-8", "replace")
    else:
        s = str(v)
    print(f"  {k}: len={len(s)} head={s[:120]!r}")

# 找 JSON 列
for k, v in zip(cols, row):
    if not v:
        continue
    try:
        d = json.loads(v if isinstance(v, str) else v.decode("utf-8", "replace"))
    except Exception:
        continue
    print(f"\n=== JSON col {k} top keys =", list(d.keys())[:30])
    home = d.get("home") or {}
    dorm = (home.get("dorm") or {}) if isinstance(home, dict) else {}
    print("  home.dorm.hero_pajamas =", json.dumps(dorm.get("hero_pajamas"), ensure_ascii=False))
    # 背包/道具
    for cand in ("items", "inventory", "bag", "item_map", "resources"):
        if cand in d:
            val = d[cand]
            s = json.dumps(val, ensure_ascii=False)
            print(f"  {cand}: len={len(s)} head={s[:300]}")
    # 找 4000002
    s = json.dumps(d, ensure_ascii=False)
    for needle in ("4000002", "4000001", "pajamas"):
        print(f"  contains {needle}:", needle in s)
