# -*- coding: utf-8 -*-
"""table_patch_cell.py —— MMap 表容器「等长单元格」原地改写（string 列写 VString key / int 列写整数）。

为什么：表数据在 raw_streaming_package/BundleFiles 的 .r 里按 4 KB 块 XOR 加密
（`MMapEncrypter.Decrypt`: plain[i] = cipher[p] ^ keys[(p + keys[(p>>12)&0xFF]) & 0xFFF]，p = 文件绝对偏移）。
只改 4 B（或 8 B）不改变表结构 ⇒ 文件长度、表索引、fingerprint 都不动，只需把目标字节按同一掩码重加密写回。

依据：ccbp:L3/azupro/D-静态反编译面/12-MMap容器与表解析.md §二十七（记录头 / 数据区 / 行读取）
     run/k157_mmap_index.py（AES 头 + XOR 公式 + 容器路径）

用法：
  py-run workspace:azupro/raw/azupro/tools/table_patch_cell.py --table unit --key 104029 --col model --to-key 1419699 --dry
  py-run workspace:azupro/raw/azupro/tools/table_patch_cell.py --table unit --key 104029 --col model --to-key 1419699 --apply
  py-run workspace:azupro/raw/azupro/tools/table_patch_cell.py --restore <备份文件名|latest>

判据：dry 打印 表/行/列/文件偏移/原值/新值；apply 后重读同单元格 == 新值，且文件长度不变。
回滚：--restore latest（从 vendor-backup/table_patch/ 最高时间戳副本整文件还原）。
"""
import argparse
import json
import os
import shutil
import struct
import sys
import time

from Crypto.Cipher import AES

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

TARGET = (r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data"
          r"\.res\raw_streaming_package\BundleFiles\btcfsjbn698b2kvzuoww9w.r")
KEY = bytes.fromhex("c622794f63860f3c6e18132e2f08892aff235ae89110595c1f1e3092c81cf297")
IV = bytes.fromhex("9774562a1898c9f71b4a3a0af29edfeb")
CONTENT = 4120
RUN = r"D:\Mau\WorkSpace\azupro\raw\azupro\run"
BACKUP_DIR = r"D:\Mau\WorkSpace\azupro\raw\azupro\vendor-backup\table_patch"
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


def key_table(keys, buf, base):
    """与 MMapEncrypter 同式：绝对偏移 base+i 处的 XOR 掩码。"""
    return bytes(buf[i] ^ keys[(base + i + keys[((base + i) >> 12) & 0xFF]) & 0xFFF]
                 for i in range(len(buf)))


def reencrypt(plain4, keys, abs_off):
    return bytes(plain4[i] ^ keys[(abs_off + i + keys[((abs_off + i) >> 12) & 0xFF]) & 0xFFF]
                 for i in range(len(plain4)))


def load_container():
    raw = open(TARGET, "rb").read()
    ct = raw[8:8 + 4112]
    pt = AES.new(KEY, AES.MODE_CBC, IV).decrypt(ct)
    if pt[-16:] != b"\x10" * 16:
        raise SystemExit("AES_PAD_FAIL")
    keys = pt[:4096]
    dec = key_table(keys, raw[CONTENT:], CONTENT)
    return raw, keys, dec


def table_geom(dec, entries, name):
    off = entries[name]
    s = off - CONTENT
    cols = be32(dec, s + 12)
    rows_hdr = be32(dec, s + 16)
    fp, cm, ty, nm = be32(dec, s + 20), be32(dec, s + 24), be32(dec, s + 28), be32(dec, s + 32)
    base = s + 40
    types = parse_strs(dec[base + fp + cm:base + fp + cm + ty])
    names = parse_strs(dec[base + fp + cm + ty:base + fp + cm + ty + nm])
    ds = base + fp + cm + ty + nm
    row_width = le32(dec, ds)
    off_len = le32(dec, ds + 4)
    row_base = ds + 8 + off_len
    col_off, p = [], 0
    for c in range(cols):
        col_off.append(p)
        p += COL_W.get(types[c], 4)
    if p != row_width:
        raise SystemExit("ROW_LAYOUT_MISMATCH %s computed=%d actual=%d" % (name, p, row_width))
    return dict(off=off, s=s, cols=cols, rows=rows_hdr - 3, types=types, names=names,
                row_width=row_width, row_base=row_base)


def find_row(dec, g, key_val):
    """键列可能是 int(4B) 或 long(8B)，顺序升序，二分。"""
    key_w = COL_W.get(g["types"][0], 4)
    lo, hi = 0, g["rows"] - 1
    while lo <= hi:
        mid = (lo + hi) // 2
        p = g["row_base"] + mid * g["row_width"]
        v = (struct.unpack_from("<Q", dec, p)[0] if key_w == 8
             else le32(dec, p))
        if v == key_val:
            return mid
        if v < key_val:
            lo = mid + 1
        else:
            hi = mid - 1
    return None


def cell_offset(g, row, col):
    return g["row_base"] + row * g["row_width"] + g["cols_off"][col]


def main():
    global TARGET
    ap = argparse.ArgumentParser()
    ap.add_argument("--table")
    ap.add_argument("--key")
    ap.add_argument("--col")
    ap.add_argument("--to-key", dest="to_key")
    ap.add_argument("--to-int", dest="to_int")
    ap.add_argument("--target", default=TARGET)
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--restore")
    a = ap.parse_args()
    TARGET = a.target

    if a.restore:
        os.makedirs(BACKUP_DIR, exist_ok=True)
        files = sorted(f for f in os.listdir(BACKUP_DIR) if f.endswith(".r"))
        if not files:
            print("ERR|NO_BACKUP")
            return 2
        pick = files[-1] if a.restore == "latest" else a.restore
        src = os.path.join(BACKUP_DIR, pick)
        shutil.copyfile(src, TARGET)
        print("RESTORED|%s -> %s" % (src, TARGET))
        return 0

    if not (a.table and a.key and a.col):
        print("ERR|ARGS|need --table --key --col")
        return 2
    entries = {n: o for n, o in json.load(open(os.path.join(RUN, "k158_index.json"),
                                              encoding="utf-8"))["entries"]}
    raw, keys, dec = load_container()
    g = table_geom(dec, entries, a.table)
    g["cols_off"] = []
    p = 0
    for c in range(g["cols"]):
        g["cols_off"].append(p)
        p += COL_W.get(g["types"][c], 4)
    if a.col not in g["names"]:
        print("ERR|NO_COL|%s 可用列: %s" % (a.col, ",".join(g["names"][:20])))
        return 2
    col = g["names"].index(a.col)
    row = find_row(dec, g, int(a.key))
    if row is None:
        print("ERR|NO_ROW|%s key=%s" % (a.table, a.key))
        return 2
    off = cell_offset(g, row, col)
    old = le32(dec, off)
    new = int(a.to_key) if a.to_key is not None else int(a.to_int)
    print("table=%s key=%s row=%d col=%s(%d) type=%s content_off=%d file_off=%d old=%d new=%d len=%d"
          % (a.table, a.key, row, a.col, col, g["types"][col], off, off + CONTENT, old, new, len(raw)))

    if not a.apply:
        print("DRY|no write（加 --apply 落盘）")
        return 0
    if old == new:
        print("NO_CHANGE|已是目标值")
        return 0

    os.makedirs(BACKUP_DIR, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    bak = os.path.join(BACKUP_DIR, "%s_%s.r" % (os.path.basename(TARGET), stamp))
    shutil.copyfile(TARGET, bak)

    buf = bytearray(raw)
    plain = struct.pack("<I", new)
    buf[off + CONTENT:off + CONTENT + 4] = reencrypt(plain, keys, off + CONTENT)
    with open(TARGET, "wb") as f:
        f.write(buf)

    # 读回校验：重解容器，同单元格 == 新值；文件长度不变
    raw2, _, dec2 = load_container()
    got = le32(dec2, off)
    print("WROTE|backup=%s bytes=%d->%d verify=%d %s"
          % (bak, len(raw), len(raw2), got, "OK" if got == new and len(raw2) == len(raw) else "FAIL"))
    return 0 if got == new else 1


if __name__ == "__main__":
    sys.exit(main())
