# -*- coding: utf-8 -*-
"""tables_selfexport_localized.py —— 自持 Tables：本机 MMap + vstring + 357 张语言表（同卷 19,367,520 后）。

lang 表格式：cols=['id'(int64), 'value'(string=vstring key)] —— id 就是表里文本列落出的「文本 id」
（如 4337921263927808）。**id 跨表会撞**（同号不同表不同文案）⇒ 每张 core 表用「id 交集最大」
配到自己的 lang 表（world_borthpos → lang#343，1418/1418 命中）。
"""
import hashlib, json, os, re, struct, sys, time
from collections import defaultdict

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tables_selfscan as S
from k178_vstring import VStr

DELTA = 1024
BASE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUT_ROOT = os.path.join(BASE, "tables_self")
OUT_TABLES = os.path.join(OUT_ROOT, "Tables")
NUM = re.compile(r"^\d{6,}$")

_cache = {}
def vstr(v, key):
    s = _cache.get(key)
    if s is None:
        st, _, s = v.get(key)
        s = s if st == "OK" else ""
        _cache[key] = s
    return s

def load_lang_tables(dec):
    pos = 0; recs = []
    while True:
        i = dec.find(b"LRGB", pos)
        if i < 0: break
        if dec[i + 4:i + 8] == b"1001" and i >= 4:
            t = S.Table(dec, i - 4 + 4120, "x")
            if t.cols == 2 and t.types == ["int64", "string"] and t.names == ["id", "value"]:
                d = {}
                for r in range(t.rows):
                    rb = t.row_base + r * t.row_width
                    tid = struct.unpack_from("<Q", dec, rb + t.offs[0])[0]
                    key = struct.unpack_from("<I", dec, rb + t.offs[1])[0]
                    d[tid] = key
                recs.append(d)
        pos = i + 1
    return recs

def main(argv):
    dec = open(S.DEC, "rb").read()
    entries = dict(json.load(open(S.IDX, encoding="utf-8"))["entries"])
    v = VStr()
    langs = load_lang_tables(dec)
    print("lang tables:", len(langs))
    # 倒排：文本 id → [lang_idx]
    inv = defaultdict(list)
    for li, d in enumerate(langs):
        for tid in d:
            inv[tid].append(li)

    names = sorted(entries) if "--all" in argv else (argv[argv.index("--tables") + 1].split(",") if "--tables" in argv else
             ["scene_mode", "game", "world_borthpos", "hero", "common_item"])
    os.makedirs(OUT_TABLES, exist_ok=True)
    t0 = time.time()
    manifest = []; total_rows = 0; total_bytes = 0; matched_lang = 0; unmatched_tables = []
    for idx_n, n in enumerate(names):
        t = S.Table(dec, entries[n], n)
        cols = [{"name": t.names[c] if c < len(t.names) else ("col%d" % c),
                 "type": t.types[c] if c < len(t.types) else "?"} for c in range(t.cols)]
        # 第一遍：读行（字符串先存原始解析值）
        rows = []
        for r in range(t.rows):
            rb = t.row_base + r * t.row_width
            row = {}
            for c in range(t.cols):
                tp = t.types[c] if c < len(t.types) else "?"
                w = S.COL_W.get(tp, 4)
                raw = struct.unpack_from("<Q" if w == 8 else "<I", dec, rb + t.offs[c])[0]
                if tp == "string":
                    row[cols[c]["name"]] = vstr(v, raw + DELTA)
                elif tp == "float":
                    row[cols[c]["name"]] = struct.unpack("<f", struct.pack("<I", raw))[0]
                elif tp == "bool":
                    row[cols[c]["name"]] = 1 if raw else 0
                else:
                    row[cols[c]["name"]] = raw
            rows.append(row)
        # 找语言表：core 表里所有「数字型字符串」与 lang 表的 id 交集
        ids = set()
        for row in rows:
            for s in row.values():
                if isinstance(s, str) and NUM.match(s):
                    ids.add(int(s))
        best_li = None; best_c = 0
        if ids:
            cnt = defaultdict(int)
            for tid in ids:
                for li in inv.get(tid, ()):
                    cnt[li] += 1
            if cnt:
                best_li, best_c = max(cnt.items(), key=lambda kv: kv[1])
        # 替换：数值 id → 文案（并加 <col>_id）
        if best_li is not None:
            matched_lang += 1
            lmap = langs[best_li]
            for row in rows:
                extra = {}
                for k, s in list(row.items()):
                    if isinstance(s, str) and NUM.match(s):
                        tid = int(s)
                        if tid in lmap:
                            extra[k + "_id"] = s
                            row[k] = vstr(v, lmap[tid] + DELTA)
                row.update(extra)
        elif ids:
            unmatched_tables.append(n)
        p = os.path.join(OUT_TABLES, n + ".json")
        data = json.dumps(rows, ensure_ascii=False, separators=(",", ":"))
        with open(p, "w", encoding="utf-8") as f:
            f.write(data)
        b = data.encode("utf-8")
        manifest.append({"name": n, "section": "core", "rows": len(rows), "columns": len(cols),
                         "file": "Tables/" + n + ".json", "sha256": hashlib.sha256(b).hexdigest(), "bytes": len(b)})
        total_rows += len(rows); total_bytes += len(b)
        if (idx_n + 1) % 200 == 0:
            print("  ... %d/%d (%.0fs)" % (idx_n + 1, len(names), time.time() - t0))

    if len(names) > 5:
        index = {"complete": True, "coreTables": len(manifest), "totalTables": len(manifest),
                 "totalRows": total_rows, "jsonBytes": total_bytes,
                 "generator": "tables_selfexport_localized.py (local client MMap + vstring + 357 lang tables; DELTA=1024)",
                 "tables": manifest}
        with open(os.path.join(OUT_ROOT, "tables_index.json"), "w", encoding="utf-8") as f:
            json.dump(index, f, ensure_ascii=False)
    print("WROTE tables=%d rows=%d bytes=%d langMatched=%d unmatched=%d in %.0fs" %
          (len(manifest), total_rows, total_bytes, matched_lang, len(unmatched_tables), time.time() - t0))
    print("unmatched sample:", unmatched_tables[:10])
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv))
