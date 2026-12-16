# -*- coding: utf-8 -*-
"""k166_read_table.py —— 通用 read_table(name)：MMap 容器 → 任意表 → 行/单元格。

🔴 口径（#135）：MMap 是**对照面**——日常查表值先读 `workspace:azupro/raw/azupro/tables/Tables/<表>.json`（3217420 数据集，2264 表 / 270,105 行）；只有核对容器本体、数据集缺表、或做行数对账时才走本脚本。

依据（全部实读，见 ccbp:L3/azupro/D-静态反编译面/12-MMap容器与表解析.md §二十六–§二十八）：
  content.bin = k157 解出的整卷（file[4120:] XOR 后），表 offset 是**文件绝对偏移** ⇒ 记录起点 = offset − 4120
  记录头：+0 u32 LE total / +4 "LRGB" / +8 "1001" / +12 BE cols / +16 BE rows（含 3 行 scheme）
          +20 BE fpLen / +24 cmLen / +28 tyLen / +32 nmLen / +36 u32 LE dataLen
  段：fingerprint / comments / types / names（types/names 每条 = [u8 len][bytes][0x16]）
  数据区：[u32 rowWidth][u32 offTableLen=dataRows*4][offTable=dataRows×u32][dataRows × rowWidth]
  列宽恒 4 B（实测 scene_mode 24/6 · world_city 96/24 · game 12/3 · world_area 116/29）
  类型码：0 未知 / 1..4 int（1/2/3/4 B 语义，行内仍 4 B）/ 5 float / 6 string / 7 Vector2|Vector3

用法：
  py-run workspace:azupro/raw/azupro/run/k166_read_table.py --stats                     # 计数判据自检
  py-run workspace:azupro/raw/azupro/run/k166_read_table.py --list                      # 2264 表名
  py-run workspace:azupro/raw/azupro/run/k166_read_table.py scene_mode                  # 表概览 + 全部行
  py-run workspace:azupro/raw/azupro/run/k166_read_table.py world_city --row 700        # 按 id 取行
  py-run workspace:azupro/raw/azupro/run/k166_read_table.py hero --head 5               # 前 5 行
  py-run workspace:azupro/raw/azupro/run/k166_read_table.py game --grep HOME_ID         # 单元格子串过滤
"""
import json
import os
import struct
import sys

RUN = os.path.dirname(os.path.abspath(__file__))
DEC = os.path.normpath(os.path.join(RUN, "..", "raw", "table-decoded", "content.bin"))
IDX = os.path.join(RUN, "k158_index.json")
EXPECT = {"content_bytes": 28826270, "tables": 2264,
          "scene_mode": 34, "world_city": 742, "game": 1213}


def be32(b, o):
    return struct.unpack_from(">I", b, o)[0]


def le32(b, o):
    return struct.unpack_from("<I", b, o)[0]


def parse_strs(seg):
    """段格式实测：每条 = [0x16][u8 len][bytes]（0x16 是**前置**分隔符，不是后置）。

    出处：scene_mode 段 hex —— `16 03 696e74` × 6 = ty 30；`16 02 6964` … = nm 79（D/12 §二十七；
    旧 k162 按后置分隔解析，首个 len 读到的是整段长度 → 段被当成一条）。"""
    out = []
    p = 0
    n = len(seg)
    while p < n:
        if seg[p] != 0x16:
            break
        p += 1
        if p >= n:
            break
        ln = seg[p]
        p += 1
        if ln == 0 or p + ln > n:
            break
        raw = seg[p:p + ln]
        p += ln
        try:
            out.append(raw.decode("utf-8"))
        except Exception:
            out.append(raw.hex())
    return out


COL_W = {"int": 4, "float": 4, "string": 4, "long": 8, "int64": 8,
         "Vector2": 8, "vector2": 8, "Vector3": 12, "vector3": 12}


class Table(object):
    def __init__(self, dec, off, name):
        self.dec = dec
        self.name = name
        self.off = off
        s = off - 4120
        self.tag = dec[s + 4:s + 8]
        self.ver = dec[s + 8:s + 12]
        self.cols = be32(dec, s + 12)
        self.rows_hdr = be32(dec, s + 16)
        fp, cm, ty, nm = be32(dec, s + 20), be32(dec, s + 24), be32(dec, s + 28), be32(dec, s + 32)
        self.data_len = le32(dec, s + 36)
        base = s + 40
        self.types = parse_strs(dec[base + fp + cm:base + fp + cm + ty])
        self.names = parse_strs(dec[base + fp + cm + ty:base + fp + cm + ty + nm])
        ds = base + fp + cm + ty + nm
        self.data_start = ds
        self.row_width = le32(dec, ds)
        self.off_len = le32(dec, ds + 4)
        self.rows = self.rows_hdr - 3
        self.off_table = ds + 8
        self.row_base = ds + 8 + self.off_len
        self.ok = (self.tag == b"LRGB" and self.ver == b"1001")

    def col_offsets(self):
        """每列的字节偏移（按类型宽度累加）：int/float/string 4 B · long 8 B · Vector2 8 B · Vector3 12 B。
        自检：offs[-1] + 末列宽 == rowWidth（不符时打印 WARN）。"""
        offs = []
        p = 0
        for c in range(self.cols):
            offs.append(p)
            p += COL_W.get(self.types[c] if c < len(self.types) else "?", 4)
        if p != self.row_width:
            print("WARN|row_width_layout|%s cols=%d computed=%d actual=%d types=%s"
                  % (self.name, self.cols, p, self.row_width, self.types))
        return offs

    def keys(self):
        """offTable = 列 0（键列）的取值表，宽度随键列类型：int 4 B / long 8 B（task_step 实测 1692×8=13536）。"""
        w = COL_W.get(self.types[0] if self.types else "int", 4)
        if w == 8:
            return [struct.unpack_from("<Q", self.dec, self.off_table + 8 * i)[0] for i in range(self.rows)]
        return [le32(self.dec, self.off_table + 4 * i) for i in range(self.rows)]

    def raw_row(self, r):
        if r < 0 or r >= self.rows:
            raise IndexError("row %d out of 0..%d" % (r, self.rows - 1))
        base = self.row_base + r * self.row_width
        offs = self.col_offsets()
        out = []
        for c in range(self.cols):
            t = self.types[c] if c < len(self.types) else "?"
            if COL_W.get(t, 4) == 8:
                out.append(struct.unpack_from("<Q", self.dec, base + offs[c])[0])
            else:
                out.append(le32(self.dec, base + offs[c]))
        return out

    def row(self, r):
        vals = self.raw_row(r)
        out = []
        for c, v in enumerate(vals):
            t = self.types[c] if c < len(self.types) else "?"
            if t == "float":
                out.append(struct.unpack("<f", struct.pack("<I", v))[0])
            elif t == "string":
                out.append(self.string_of(v))
            else:
                out.append(v)
        return out

    def string_of(self, v):
        """字符串列：4 B 值是偏移。先按「文件绝对偏移 / 记录相对偏移 / 内容相对偏移」三解探测。"""
        for label, base in (("abs", 0), ("rec", self.off),
                            ("data", self.data_start + 4120), ("idx", 4120)):
            p = base + v
            if 0 <= p < len(self.dec) - 2:
                s = self.str_at(p)
                if s:
                    return "%s@%d" % (s, v)
        return "#%d" % v

    def str_at(self, p):
        dec = self.dec
        ln = struct.unpack_from("<H", dec, p)[0]
        if 0 < ln < 512 and p + 2 + ln <= len(dec):
            raw = dec[p + 2:p + 2 + ln]
            try:
                s = raw.decode("utf-8")
            except Exception:
                return None
            if all(32 <= ord(ch) or ch in "\t\n" for ch in s):
                return s
        # 退化：NUL 结尾
        e = dec.find(b"\x00", p, p + 256)
        if e > p:
            try:
                s = dec[p:e].decode("utf-8")
            except Exception:
                return None
            if all(32 <= ord(ch) for ch in s):
                return s
        return None


def load():
    if not os.path.exists(DEC):
        print("MISSING|%s（先跑 k157_mmap_index.py）" % DEC)
        raise SystemExit(3)
    dec = open(DEC, "rb").read()
    entries = json.load(open(IDX, encoding="utf-8"))["entries"]
    return dec, {n: o for n, o in entries}


def cmd_stats(dec, entries):
    print("content_bytes=%d（期望 %d）%s" % (len(dec), EXPECT["content_bytes"],
          "OK" if len(dec) == EXPECT["content_bytes"] else "MISMATCH"))
    print("tables=%d（期望 %d）%s" % (len(entries), EXPECT["tables"],
          "OK" if len(entries) == EXPECT["tables"] else "MISMATCH"))
    bad = 0
    for name, want in (("scene_mode", EXPECT["scene_mode"]),
                       ("world_city", EXPECT["world_city"]),
                       ("game", EXPECT["game"])):
        t = Table(dec, entries[name], name)
        mark = "OK" if t.rows == want else "MISMATCH"
        if not t.ok:
            mark += "|HEAD_BAD"
        bad += 0 if (t.rows == want and t.ok) else 1
        print("%s rows=%d（期望 %d）cols=%d rowWidth=%d offLen=%d(head %d*4) %s"
              % (name, t.rows, want, t.cols, t.row_width, t.off_len, t.rows, mark))
    return 0 if bad == 0 else 1


def main(argv):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    dec, entries = load()
    args = [a for a in argv[1:]]
    if "--stats" in args:
        return cmd_stats(dec, entries)
    if "--list" in args:
        names = sorted(entries)
        print("tables=%d" % len(names))
        for n in names:
            print(n)
        return 0
    if not args:
        print("usage: k166_read_table.py <table> [--row <id>] [--head N] [--grep KW] [--all] [--stats] [--list]")
        return 2
    name = args[0]
    if "--find" in args and len(args) >= 3:
        # --find <ascii>：在解码内容里搜字节，列出偏移（用于反解字符串池基址）
        needle = args[args.index("--find") + 1].encode("utf-8")
        hits = []
        p = dec.find(needle)
        while p >= 0 and len(hits) < 40:
            hits.append(p)
            p = dec.find(needle, p + 1)
        print("needle=%r hits=%d %s" % (needle, len(hits), hits[:40]))
        for h in hits[:6]:
            print("  ctx[%d-8]=%s" % (h, dec[max(0, h - 8):h + len(needle) + 8].hex()))
        return 0
    if "--segs" in args and len(args) >= 4:
        # --segs <fpStart> <len>：调试段布局（确定 fp/cm/ty/nm 的真实顺序与长度前缀）
        a = int(args[args.index("--segs") + 1])
        n = int(args[args.index("--segs") + 2])
        print("hex[%d:%d]=%s" % (a, a + n, dec[a:a + n].hex()))
        print("ascii=%r" % dec[a:a + n])
        return 0
    if name not in entries:
        cand = [n for n in entries if name.lower() in n.lower()][:20]
        print("NO_TABLE|%s|similar=%s" % (name, cand))
        return 1
    t = Table(dec, entries[name], name)
    print("=== %s off=%d tag=%s ver=%s cols=%d rows_hdr=%d data_rows=%d rowWidth=%d offLen=%d dataLen=%d ok=%s"
          % (name, t.off, t.tag, t.ver, t.cols, t.rows_hdr, t.rows, t.row_width,
             t.off_len, t.data_len, t.ok))
    print("types=%s" % t.types)
    print("names=%s" % t.names)
    keys = t.keys()
    print("keys[0:10]=%s ... keys[-5:]=%s" % (keys[:10], keys[-5:]))
    row_id, head, grep, allrows = None, None, None, ("--all" in args)
    cols_want = None
    where = None
    for i, a in enumerate(args):
        if a == "--row" and i + 1 < len(args):
            row_id = int(args[i + 1])
        elif a == "--head" and i + 1 < len(args):
            head = int(args[i + 1])
        elif a == "--grep" and i + 1 < len(args):
            grep = args[i + 1]
        elif a == "--cols" and i + 1 < len(args):
            cols_want = [c for c in args[i + 1].split(",") if c]
        elif a == "--where" and i + 1 < len(args):
            k, _, v = args[i + 1].partition("=")
            where = (k, v)

    def proj(vals):
        d = dict(zip(t.names, vals))
        if cols_want:
            d = {k: d.get(k) for k in cols_want}
        return d

    def full(vals):
        return dict(zip(t.names, vals))

    idxs = []
    if row_id is not None:
        if row_id in keys:
            idxs = [keys.index(row_id)]
        else:
            print("NO_ROW|%s（keys 里没有 %d）" % (name, row_id))
            return 1
    elif head is not None:
        idxs = list(range(min(head, t.rows)))
    elif allrows:
        idxs = list(range(t.rows))
    if where is not None:
        wk, wv = where
        hit = 0
        for r in range(t.rows):
            d = full(t.row(r))
            if str(d.get(wk)) == wv:
                print("hit row#%d id=%s %s" % (r, keys[r], proj(t.row(r))))
                hit += 1
                if hit >= 40:
                    print("... (>=40 hits, truncated)")
                    break
        print("where %s=%s hits=%d" % (wk, wv, hit))
        return 0
    for r in idxs:
        print("row#%d id=%s %s" % (r, keys[r], proj(t.row(r))))
    if grep is not None:
        hit = 0
        for r in range(t.rows):
            vals = t.row(r)
            if any(grep.lower() in str(v).lower() for v in vals):
                print("hit row#%d id=%s %s" % (r, keys[r], proj(vals)))
                hit += 1
                if hit >= 30:
                    print("... (>=30 hits, truncated)")
                    break
        print("grep hits=%d" % hit)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
