"""k284_db_player.py — 只读打印 LurukaPS players 表的结构与关键段（背包 / 材料副本记录）。

用法：py-run workspace:azupro/raw/azupro/run/k284_db_player.py [needle ...]（needle 默认 items,inventory,materialDungeon）
判据：打印列名 + 顶层键 + 命中 needle 的键路径与条目数（不打印大数组内容）。
"""
import io
import json
import os
import sqlite3
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

DB = r"D:/Mau/WorkSpace/azupro/raw/azupro/raw/external/LurukaPS-src/LurukaPS-main/data/azur.sqlite"


def walk(obj, path, needles, hits, depth=0):
    if depth > 6:
        return
    if isinstance(obj, dict):
        for k, v in obj.items():
            p = path + "." + k if path else k
            if any(n.lower() in k.lower() for n in needles):
                hits.append((p, type(v).__name__, len(v) if hasattr(v, "__len__") else v))
                if isinstance(v, dict):
                    for kk, vv in list(v.items())[:12]:
                        hits.append((p + "[" + str(kk) + "]", type(vv).__name__, str(vv)[:160]))
                elif isinstance(v, list):
                    for i, vv in enumerate(v[:6]):
                        hits.append((p + "[" + str(i) + "]", type(vv).__name__, str(vv)[:160]))
            walk(v, p, needles, hits, depth + 1)
    elif isinstance(obj, list):
        for i, v in enumerate(obj[:50]):
            walk(v, path + "[" + str(i) + "]", needles, hits, depth + 1)


def main(argv):
    needles = argv[1:] or ["items", "inventory", "materialDungeon", "entrust"]
    con = sqlite3.connect(DB)
    cur = con.cursor()
    cols = [r[1] for r in cur.execute("PRAGMA table_info(players)")]
    print("players cols = %s" % cols)
    rows = list(cur.execute("SELECT * FROM players"))
    print("players rows = %d" % len(rows))
    for row in rows:
        rec = dict(zip(cols, row))
        print("  id=%s keys=%s" % (rec.get("id"), list(rec.keys())))
        for k, v in rec.items():
            if k in ("id",):
                continue
            text = v if isinstance(v, str) else None
            if text is None:
                print("   %-18s type=%s %s" % (k, type(v).__name__, str(v)[:120]))
                continue
            print("   %-18s len=%d head=%s" % (k, len(text), text[:120].replace("\n", " ")))
            try:
                data = json.loads(text)
            except Exception:
                continue
            hits = []
            walk(data, "", needles, hits)
            for h in hits[:60]:
                print("      HIT %-46s %-6s %s" % (h[0], h[1], h[2]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
