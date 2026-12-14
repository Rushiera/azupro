# -*- coding: utf-8 -*-
"""tables_selfscan.py —— 自持 Tables 第一步：扫 MMap 卷的全部 2264 表，统计结构与 string 单元格规模。"""
import json, os, struct, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

RUN = os.path.dirname(os.path.abspath(__file__))
DEC = os.path.normpath(os.path.join(RUN, "..", "raw", "table-decoded", "content.bin"))
IDX = os.path.join(RUN, "k158_index.json")

def be32(b, o): return struct.unpack_from(">I", b, o)[0]
def le32(b, o): return struct.unpack_from("<I", b, o)[0]

def parse_strs(seg):
    out = []; p = 0; n = len(seg)
    while p < n:
        if seg[p] != 0x16: break
        p += 1
        if p >= n: break
        ln = seg[p]; p += 1
        if ln == 0 or p + ln > n: break
        out.append(seg[p:p+ln].decode("utf-8", "replace")); p += ln
    return out

COL_W = {"int":4, "float":4, "string":4, "long":8, "int64":8, "Vector2":8, "vector2":8, "Vector3":12, "vector3":12}

class Table(object):
    def __init__(self, dec, off, name):
        self.dec = dec; self.name = name; self.off = off
        s = off - 4120
        self.tag = dec[s+4:s+8]; self.ver = dec[s+8:s+12]
        self.cols = be32(dec, s+12); self.rows_hdr = be32(dec, s+16)
        fp, cm, ty, nm = be32(dec, s+20), be32(dec, s+24), be32(dec, s+28), be32(dec, s+32)
        self.data_len = le32(dec, s+36)
        base = s+40
        self.types = parse_strs(dec[base+fp+cm: base+fp+cm+ty])
        self.names = parse_strs(dec[base+fp+cm+ty: base+fp+cm+ty+nm])
        ds = base+fp+cm+ty+nm
        self.data_start = ds
        self.row_width = le32(dec, ds); self.off_len = le32(dec, ds+4)
        self.rows = self.rows_hdr - 3
        self.off_table = ds+8
        self.row_base = ds+8+self.off_len
        self.ok = (self.tag == b"LRGB" and self.ver == b"1001")
        # col offsets
        offs = []; p = 0
        for c in range(self.cols):
            offs.append(p)
            p += COL_W.get(self.types[c] if c < len(self.types) else "?", 4)
        self.offs = offs
        self.warn = (p != self.row_width)

def main():
    dec = open(DEC, "rb").read()
    entries = json.load(open(IDX, encoding="utf-8"))["entries"]
    tot_rows = 0; tot_str_cells = 0; str_keys = set()
    bad = []; warn = []
    by_type = {}
    for name, off in entries:
        try:
            t = Table(dec, off, name)
            if not t.ok: bad.append((name, "head")); continue
            if t.warn: warn.append((name, t.cols, t.row_width, sum(COL_W.get(x,4) for x in t.types)))
            tot_rows += t.rows
            for c in range(t.cols):
                tp = t.types[c] if c < len(t.types) else "?"
                by_type[tp] = by_type.get(tp, 0) + t.rows
            str_cols = [c for c in range(t.cols) if (t.types[c] if c < len(t.types) else "?") == "string"]
            tot_str_cells += len(str_cols) * t.rows
            if t.rows and str_cols:
                base = t.row_base
                for r in range(t.rows):
                    rb = base + r * t.row_width
                    for c in str_cols:
                        str_keys.add(le32(dec, rb + t.offs[c]))
        except Exception as e:
            bad.append((name, repr(e)[:80]))
    print("tables=%d bad=%d warn=%d rows=%d" % (len(entries), len(bad), len(warn), tot_rows))
    print("cell types:", json.dumps(by_type, ensure_ascii=False))
    print("string cells=%d distinct keys=%d" % (tot_str_cells, len(str_keys)))
    print("bad sample:", bad[:10])
    print("warn sample:", warn[:10])
    return 0

if __name__ == "__main__":
    sys.exit(main())
