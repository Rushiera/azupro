# -*- coding: utf-8 -*-
"""只读取证：Unity Player.log 尾部（游戏日志，受控根外只读一次）"""
import os, json

P = r"C:\Users\e-hen\AppData\LocalLow\YostarJP\AzurPromiliaJP\Player.log"
OUT = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\player_log_tail.txt"

res = {"path": P, "exists": os.path.exists(P)}
if os.path.exists(P):
    res["size"] = os.path.getsize(P)
    with open(P, "r", encoding="utf-8", errors="replace") as f:
        lines = f.readlines()
    tail = lines[-200:]
    with open(OUT, "w", encoding="utf-8") as g:
        g.writelines(tail)
    res["lines"] = len(lines)
    res["tail_written"] = len(tail)

print(json.dumps(res, ensure_ascii=False, indent=1))
if os.path.exists(P):
    for ln in lines[-80:]:
        print(ln.rstrip()[:400])
