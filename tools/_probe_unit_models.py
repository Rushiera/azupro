# -*- coding: utf-8 -*-
"""探针：unit 表所有行的 model 键 → VString 串，列出睡衣/角色模型家族。"""
import json, struct, sys

sys.path.insert(0, r"D:\Mau\WorkSpace\azupro\raw\azupro\tools")
from i18n_pool_align import Pool  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DEC = r"D:\Mau\WorkSpace\azupro\raw\azupro\raw\table-decoded\content.bin"
IDX = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\k158_index.json"
POOL = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res\raw_base_package\sgxxa7se87k97fk2wumbma.r"

COL_W = {"int": 4, "float": 4, "string": 4, "long": 8, "Vector2": 8, "Vector3": 12}


def be32(b, o):
    return struct.unpack_from(">I", b, o)[0]


def le32(b, o):
    return struct.unpack_from("<I", b, o)[0]


def parse_strs(seg):
    out, p, n = [], 0, len(seg)
    while p < n and seg[p] == 0x16:
        p += 1
        ln = seg[p]
        p += 1
        out.append(seg[p:p + ln].decode("utf-8", "replace"))
        p += ln
    return out


dec = open(DEC, "rb").read()
entries = {n: o for n, o in json.load(open(IDX, encoding="utf-8"))["entries"]}
off = entries["unit"]
s = off - 4120
cols = be32(dec, s + 12)
rows_hdr = be32(dec, s + 16)
fp, cm, ty, nm = be32(dec, s + 20), be32(dec, s + 24), be32(dec, s + 28), be32(dec, s + 32)
base = s + 40
types = parse_strs(dec[base + fp + cm:base + fp + cm + ty])
ds = base + fp + cm + ty + nm
row_width = le32(dec, ds)
off_len = le32(dec, ds + 4)
rows = rows_hdr - 3
row_base = ds + 8 + off_len

cols_off, p = [], 0
for c in range(cols):
    cols_off.append(p)
    p += COL_W.get(types[c], 4)
print("unit: cols=%d rows=%d rowWidth=%d layout_ok=%s" % (cols, rows, row_width, p == row_width))

rows_data = []
for r in range(rows):
    rb = row_base + r * row_width
    row = []
    for c in range(cols):
        if COL_W.get(types[c], 4) == 8:
            row.append(struct.unpack_from("<Q", dec, rb + cols_off[c])[0])
        else:
            row.append(le32(dec, rb + cols_off[c]))
    rows_data.append(row)

need = set()
for row in rows_data:
    need.add(row[1])
    need.add(row[2])

pool = Pool(POOL)
text_map = {}
for k, o, ln, b in pool.iter_strings():
    if k in need:
        text_map[k] = b.decode("utf-8", "replace")
print("resolved %d / %d keys" % (len(text_map), len(need)))

for row in rows_data:
    if row[0] in (104018, 104029, 104030, 104031, 104032):
        print("\nunit %d:" % row[0])
        print("  model  #%d -> %s" % (row[1], text_map.get(row[1], "<miss>")))
        print("  anim   #%d -> %s" % (row[2], text_map.get(row[2], "<miss>")))

print("\n=== 所有 model 含 pre_1_07_1010xx 的 unit ===")
for row in rows_data:
    t = text_map.get(row[1], "")
    if "pre_1_07_1010" in t:
        print("  unit %d: %s" % (row[0], t[:130]))
