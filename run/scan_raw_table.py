# -*- coding: utf-8 -*-
"""在 raw 包的 .r 里找 `table_data.bytes`：XOR 0x40 后统计 UTF-8 日文/ASCII 密度。

依据（静态 verified）：
  - `TableMgr.GetMMapStream` 用 `AzurAssets.LoadRawFileSync("Config/NewTableMMap/table_data.bytes")`
    → YooAsset 的 **raw file**（raw_*_package 由 `RawFileBuildPipeline` 产出，manifest 里已见该字样）
  - `Lens.Framework.FileStreamDecryption.ReadFileData/Text` 对 raw file 做 `byte ^= 0x40`
  ⇒ 正确的读取姿势 = 读文件 → 每字节 XOR 0x40 → 得到原文件

本脚本对每个 .r 读前 N KB（默认 64 KB），XOR 0x40 后统计：
  jp   = UTF-8 日文三字节序列数（E3 81/82/83 起）
  asc  = ≥6 长可打印 ASCII 串数
  pr   = 可打印比例
输出 top（按 jp+asc 排序）并落盘 jsonl。

用法：py-run scan_raw_table.py <package> [N_KB] [limit]
判据：若某文件 jp/asc 密度显著高于其它（且 >1000），高度疑似表数据/文本资源。
"""
import glob
import json
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res"
PKG = sys.argv[1] if len(sys.argv) > 1 else "raw_nostreaming_package"
NKB = int(sys.argv[2]) if len(sys.argv) > 2 else 64
LIMIT = int(sys.argv[3]) if len(sys.argv) > 3 else 25

ASC = re.compile(rb"[\x20-\x7e]{6,}")
# 日文 UTF-8：E3 81/82/83 开头，后两字节 80..BF（粗略）
JP3 = re.compile(rb"[\xe3][\x81\x82\x83][\x80-\xbf]")

d = os.path.join(ROOT, PKG)
files = sorted(glob.glob(os.path.join(d, "*.r")))
print("pkg=%s files=%d  head=%dKB" % (PKG, len(files), NKB), flush=True)

rows = []
for p in files:
    try:
        with open(p, "rb") as f:
            b = f.read(NKB * 1024)
    except Exception:
        continue
    if not b:
        continue
    x = bytes(c ^ 0x40 for c in b)
    jp = len(JP3.findall(x))
    asc = len(ASC.findall(x))
    pr = sum(1 for c in x if 32 <= c < 127) / float(len(x))
    rows.append({"file": os.path.basename(p), "size": os.path.getsize(p),
                 "jp": jp, "asc": asc, "pr": round(pr, 3)})

rows.sort(key=lambda r: -(r["jp"] + r["asc"]))
out = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\scan_raw_%s.jsonl" % PKG
with open(out, "w", encoding="utf-8") as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

print("scanned=%d  -> %s" % (len(rows), out), flush=True)
print("== top %d（jp+asc 降序）==" % LIMIT, flush=True)
for r in rows[:LIMIT]:
    print("  jp=%-6d asc=%-6d pr=%.2f %10d  %s" % (r["jp"], r["asc"], r["pr"], r["size"], r["file"]), flush=True)
print("\n== 分布 ==", flush=True)
for th in (0, 10, 100, 1000, 5000, 20000):
    n = sum(1 for r in rows if r["jp"] + r["asc"] >= th)
    print("  jp+asc >= %-6d : %d 文件" % (th, n), flush=True)
