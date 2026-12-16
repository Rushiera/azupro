# -*- coding: utf-8 -*-
"""raw_nostreaming_package 全量 XOR0x40 解码 → 判定类型 → 找表。

用法：py-run k122_nostream_decode.py [--save]
判据：XOR 后首字节是 { / [ 且 UTF-8 可解 = 文本配置；含 table/TD 关键词 = 表候选。
"""
import json
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res\raw_nostreaming_package"
OUTD = r"D:\Mau\WorkSpace\azupro\raw\azupro\raw\nextable-decoded"
SAVE = "--save" in sys.argv

os.makedirs(OUTD, exist_ok=True)
files = sorted(f for f in os.listdir(BASE) if f.endswith(".r"))
stats = {"text": 0, "binary": 0, "json": 0}
kw_hits = []
index = []

for f in files:
    with open(os.path.join(BASE, f), "rb") as fh:
        data = fh.read()
    x = bytes(c ^ 0x40 for c in data)
    txt = None
    try:
        t = x.decode("utf-8")
        if t[:1] in "{[" or (sum(1 for c in t[:200] if c.isprintable() or c in "\r\n\t") / max(1, len(t[:200])) > 0.95):
            txt = t
    except Exception:
        txt = None
    if txt is None:
        stats["binary"] += 1
        continue
    stats["text"] += 1
    is_json = False
    try:
        obj = json.loads(txt)
        is_json = True
        stats["json"] += 1
    except Exception:
        obj = None
    names = []
    if isinstance(obj, dict):
        names = list(obj.keys())[:6]
    low = txt[:2000].lower()
    if "table" in low or re.search(r"\b(TD|td)[A-Z]", txt[:2000]) or "hero" in low:
        kw_hits.append((f, len(data), names, txt[:160].replace("\n", " ")))
    index.append({"file": f, "size": len(data), "json": is_json, "keys": names[:12], "head": txt[:200]})
    if SAVE:
        with open(os.path.join(OUTD, f + ".json"), "w", encoding="utf-8") as w:
            w.write(txt)

print("files=%d text=%d json=%d binary=%d" % (len(files), stats["text"], stats["json"], stats["binary"]), flush=True)
print("\n-- keyword hits: %d --" % len(kw_hits), flush=True)
for f, sz, names, head in kw_hits[:25]:
    print("  %-26s %7d keys=%s\n      %s" % (f, sz, names, head), flush=True)

with open(r"D:\Mau\WorkSpace\azupro\raw\azupro\raw\nextable-decoded\index.json", "w", encoding="utf-8") as w:
    json.dump(index, w, ensure_ascii=False, indent=1)
print("\nindex -> raw/nextable-decoded/index.json  saved_decoded=%s" % SAVE, flush=True)
