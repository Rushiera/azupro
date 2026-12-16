# -*- coding: utf-8 -*-
import json, os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
root = r"D:\Mau\WorkSpace\azupro\raw\azupro\tables_self"
idx = json.load(open(os.path.join(root, "tables_index.json"), encoding="utf-8"))
print("manifest: complete=%s core=%s total=%s rows=%s bytes=%s tables[]=%d" % (
    idx.get("complete"), idx.get("coreTables"), idx.get("totalTables"), idx.get("totalRows"), idx.get("jsonBytes"), len(idx.get("tables", []))))
print("sample row:", idx["tables"][0])
# LurukaPS tableExportManifest 校验面复刻
ok = True
rows = [r for r in idx["tables"] if not r.get("section") or r.get("section") == "core"]
if idx.get("coreTables") != len(rows) or idx.get("totalTables") != len(idx["tables"]): ok = False
names = set(r["name"] for r in idx["tables"])
if len(names) != len(idx["tables"]): ok = False
for r in idx["tables"][:3]:
    assert os.path.basename(r["file"]) == r["name"] + ".json", r
print("manifest self-check:", "PASS" if ok else "FAIL")

def peek(f, pred, n=2):
    p = os.path.join(root, "Tables", f + ".json")
    d = json.load(open(p, encoding="utf-8"))
    out = [r for r in d if pred(r)][:n]
    for r in out: print("  ", f, json.dumps(r, ensure_ascii=False)[:300])
peek("world_borthpos", lambda r: r.get("id") == 10001)
peek("abbys_buff", lambda r: r.get("id") == 1010001)
peek("hero", lambda r: r.get("id") == 101003)
peek("common_item", lambda r: r.get("id") == 9000)
peek("game", lambda r: r.get("title") == "HOME_ID")
