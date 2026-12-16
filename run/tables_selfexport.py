# -*- coding: utf-8 -*-
"""tables_selfexport.py —— 自持 Tables 导出：本机 MMap 卷 + vstring 池 → LurukaPS 吃的表 JSON + manifest。

判据（2026-12-15 本轮实测）：
  · 表记录布局 → run/k166_read_table.py（verified）
  · string 列单元格 = VString key；**当前池下标 = 单元格值 + 1024**（DELTA）
  · 文本列（name/desc…）落出来的是「文本 id」（与社区导出的 *_id 同值）——本版不含本地化字典

用法：
  py-run workspace:azupro/raw/azupro/run/tables_selfexport.py --all
  py-run workspace:azupro/raw/azupro/run/tables_selfexport.py --tables game,world_borthpos,scene_mode,hero,common_item
"""
import hashlib, json, os, struct, sys, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tables_selfscan as S
from k178_vstring import VStr

DELTA = 1024
BASE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUT_ROOT = os.path.join(BASE, "tables_self")
OUT_TABLES = os.path.join(OUT_ROOT, "Tables")

CACHE = {}

def vstr(v, key):
    s = CACHE.get(key)
    if s is None:
        st, _, s = v.get(key)
        s = s if st == "OK" else None
        CACHE[key] = s if s is not None else "\u0000ERR"
    if s == "\u0000ERR":
        return None
    return s

def val_of(t, raw, c, v):
    tp = t.types[c] if c < len(t.types) else "?"
    if tp == "string":
        return vstr(v, raw[c] + DELTA)
    if tp == "float":
        return struct.unpack("<f", struct.pack("<I", raw[c]))[0]
    if tp == "bool":
        return 1 if raw[c] else 0
    return raw[c]

def col_specs(t):
    return [{"name": t.names[c] if c < len(t.names) else ("col%d" % c),
             "type": t.types[c] if c < len(t.types) else "?"} for c in range(t.cols)]

def export_table(name, dec, entries, v):
    t = S.Table(dec, entries[name], name)
    cols = col_specs(t)
    offs = t.offs
    out = []
    for r in range(t.rows):
        rb = t.row_base + r * t.row_width
        row = {}
        for c in range(t.cols):
            tp = t.types[c] if c < len(t.types) else "?"
            w = S.COL_W.get(tp, 4)
            if w == 8:
                raw = struct.unpack_from("<Q", dec, rb + offs[c])[0]
            else:
                raw = struct.unpack_from("<I", dec, rb + offs[c])[0]
            if tp == "string":
                row[cols[c]["name"]] = vstr(v, raw + DELTA)
            elif tp == "float":
                row[cols[c]["name"]] = struct.unpack("<f", struct.pack("<I", raw))[0]
            elif tp == "bool":
                row[cols[c]["name"]] = 1 if raw else 0
            else:
                row[cols[c]["name"]] = raw
        out.append(row)
    return cols, out

def main(argv):
    dec = open(S.DEC, "rb").read()
    entries = dict(json.load(open(S.IDX, encoding="utf-8"))["entries"])
    v = VStr()
    if "--all" in argv:
        names = sorted(entries)
    elif "--tables" in argv:
        names = argv[argv.index("--tables") + 1].split(",")
    else:
        names = ["scene_mode", "game", "world_borthpos", "hero", "common_item"]
    os.makedirs(OUT_TABLES, exist_ok=True)
    t0 = time.time()
    manifest_rows = []
    total_rows = 0
    total_bytes = 0
    written = 0
    for i, n in enumerate(names):
        cols, rows = export_table(n, dec, entries, v)
        p = os.path.join(OUT_TABLES, n + ".json")
        data = json.dumps(rows, ensure_ascii=False, separators=(",", ":"))
        with open(p, "w", encoding="utf-8") as f:
            f.write(data)
        b = data.encode("utf-8")
        manifest_rows.append({"name": n, "section": "core", "rows": len(rows), "columns": len(cols),
                              "file": "Tables/" + n + ".json", "sha256": hashlib.sha256(b).hexdigest(), "bytes": len(b)})
        total_rows += len(rows); total_bytes += len(b); written += 1
        if written % 200 == 0:
            print("  ... %d/%d (%.0fs)" % (written, len(names), time.time() - t0))
    if "--all" in argv or len(names) > 5:
        idx = {"complete": True, "coreTables": len(manifest_rows), "totalTables": len(manifest_rows),
               "totalRows": total_rows, "jsonBytes": total_bytes,
               "generator": "tables_selfexport.py (local client MMap + vstring pool; DELTA=1024)",
               "localization": "none (text fields carry text ids)",
               "tables": manifest_rows}
        with open(os.path.join(OUT_ROOT, "tables_index.json"), "w", encoding="utf-8") as f:
            json.dump(idx, f, ensure_ascii=False)
    print("WROTE tables=%d rows=%d bytes=%d err=%d in %.0fs -> %s" % (written, total_rows, total_bytes,
          sum(1 for x in CACHE.values() if x == "\u0000ERR"), time.time() - t0, OUT_ROOT))
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv))
