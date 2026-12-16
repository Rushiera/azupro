# -*- coding: utf-8 -*-
"""k151: 计数判据核对（bundle 名单行数 + 默认映射跳表 21 项）。"""
import io
import sys

# 1) 9,263 bundle 名单
p = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\bundle_names.jsonl"
n = 0
err = 0
with io.open(p, "r", encoding="utf-8", errors="replace") as f:
    for ln in f:
        if not ln.strip():
            continue
        n += 1
        if '"err"' in ln and not '"err":0' in ln and not '"err": 0' in ln:
            err += 1
print("bundle_names.jsonl lines=%d err_lines=%d" % (n, err))

# 2) 跳表 21 项（RVA 0x64FDC74 起 84 B；il2cpp 段 RVA->file offset = -0x1200）
dll = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\GameAssembly.dll"
with open(dll, "rb") as f:
    f.seek(0x64FDC74 - 0x1200)
    b = f.read(84)
vals = [int.from_bytes(b[i:i + 4], "little") for i in range(0, 84, 4)]
print("jump_table count=%d values=%s" % (len(vals), vals))
