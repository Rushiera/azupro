# -*- coding: utf-8 -*-
"""tables_selfexport.py —— 自持 Tables 试验：MMap 卷 + vstring 池 → LurukaPS 吃的表 JSON。

判据（本轮实测）：
  · 表记录布局见 k166_read_table.py（已 verified）
  · string 列单元格 = VString key；**当前池下标 = 单元格值 + 1024**（DELTA）
    实测：game 行 key 885570 → +1024=886594 → 'ENGAGE_SPEED'（与社区导出 3217420 一致）
         world_borthpos 10001 borthPoint key 1478330 → +1024=1479354 → '-107.1|...|0'
  · 文本型字段（name/desc 等）在池里落出来的是「文本 id」（如 42953967927552），与社区导出的 *_id 列同值

用法：
  py-run workspace:azupro/run/tables_selfexport.py --tables game,world_borthpos,scene_mode,hero
  py-run workspace:azupro/run/tables_selfexport.py --all
"""
import json, os, struct, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tables_selfscan as S
from k178_vstring import VStr

DELTA = 1024
OUT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tables_self_probe", "Tables"))

def val_of(t, raw, c, v):
    tp = t.types[c] if c < len(t.types) else "?"
    if tp == "string":
        k = raw[c] + DELTA
        st, off, s = v.get(k)
        return s if st == "OK" else ("#ERR#" + str(raw[c]))
    if tp == "float":
        return struct.unpack("<f", struct.pack("<I", raw[c]))[0]
    if tp in ("long", "int64"):
        return raw[c]
    if tp == "bool":
        return 1 if raw[c] else 0
    return raw[c]

def iter_rows(t, dec):
    """yield raw int rows（按列宽）"""
    offs = t.offs
    for r in range(t.rows):
        rb = t.row_base + r * t.row_width
        row = []
        for c in range(t.cols):
            tp = t.types[c] if c < len(t.types) else "?"
            w = S.COL_W.get(tp, 4)
            if w == 8:
                row.append(struct.unpack_from("<Q", dec, rb + offs[c])[0])
            else:
                row.append(struct.unpack_from("<I", dec, rb + offs[c])[0])
        yield row

def export(name, dec, entries, v):
    t = S.Table(dec, entries[name], name)
    cols = [{"name": t.names[c] if c < len(t.names) else ("col%d" % c),
             "type": t.types[c] if c < len(t.types) else "?"} for c in range(t.cols)]
    out = []
    for raw in iter_rows(t, dec):
        out.append({cols[c]["name"]: val_of(t, raw, c, v) for c in range(t.cols)})
    return cols, out

def main(argv):
    dec = open(S.DEC, "rb").read()
    entries = dict(json.load(open(S.IDX, encoding="utf-8"))["entries"])
    v = VStr()
    names = None
    if "--all" in argv:
        names = sorted(entries)
    elif "--tables" in argv:
        names = argv[argv.index("--tables") + 1].split(",")
    else:
        names = ["scene_mode", "game", "world_borthpos", "hero", "common_item"]
    os.makedirs(OUT, exist_ok=True)
    for n in names:
        cols, rows = export(n, dec, entries, v)
        with open(os.path.join(OUT, n + ".json"), "w", encoding="utf-8") as f:
            json.dump(rows, f, ensure_ascii=False)
        print("WROTE %-20s rows=%-6d cols=%d" % (n, len(rows), len(cols)))
    print("out dir:", OUT)
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv))
