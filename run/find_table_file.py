# -*- coding: utf-8 -*-
"""找并验证 `Config/NewTableMMap/table_data.bytes` 的实际落点。

已知（静态实锤）：
  TableMgr.GetMMapStream 的文件名常量 = "Config/NewTableMMap/table_data.bytes"
  另一常量 = "Assets/ResourcesAssets/"（Path.Combine 前缀）
  且 default_package 9,263 包里没有 newtable/mmap 命名的 bundle
  ⇒ 只可能在 raw_*_package（YooAsset 的 raw file：原样文件，可能带 32 B 头 + XOR 0x40）

本脚本：
  1) 列 raw_* / static 全量按大小 top20（找超大候选）
  2) 对指定文件做「32 字节头 + XOR 0x40」解码，打印可打印比例与前 200 字符
用法：py-run find_table_file.py [文件路径...]
"""
import glob
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res"
PKGS = ("raw_base_package", "raw_nostreaming_package", "raw_streaming_package", "static_package")

print("== 各包大小 top10 ==", flush=True)
allf = []
for pkg in PKGS:
    d = os.path.join(ROOT, pkg)
    fs = [(os.path.getsize(p), p) for p in glob.glob(os.path.join(d, "*.r"))]
    fs.sort(reverse=True)
    allf += fs
    tot = sum(s for s, _ in fs)
    print("\n%s  n=%d  %.2f MB" % (pkg, len(fs), tot / 1048576.0), flush=True)
    for s, p in fs[:10]:
        print("   %12d  %s" % (s, os.path.basename(p)), flush=True)


def printable_ratio(b):
    if not b:
        return 0.0
    return sum(1 for c in b if 32 <= c < 127 or c in (9, 10, 13)) / float(len(b))


print("\n== 候选解码（32B 头 / XOR 0x40 / 两者） ==", flush=True)
targets = sys.argv[1:]
if not targets:
    for s, p in allf[:6]:
        targets.append(p)
for p in targets:
    raw = open(p, "rb").read()
    print("\n%s  %d B" % (os.path.basename(p), len(raw)), flush=True)
    variants = {
        "raw": raw,
        "xor40": bytes(c ^ 0x40 for c in raw),
        "skip32": raw[32:],
        "skip32+xor40": bytes(c ^ 0x40 for c in raw[32:]),
    }
    for tag, b in variants.items():
        head = b[:64]
        pr = printable_ratio(b[:4096])
        txt = "".join(chr(c) if 32 <= c < 127 else "." for c in head)
        print("   %-14s printable(4K)=%.2f  %s | %s" % (tag, pr, head.hex()[:96], txt[:60]), flush=True)
