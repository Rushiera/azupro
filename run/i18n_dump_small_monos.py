# -*- coding: utf-8 -*-
"""只读：列 resources.assets 里 byte_size 在指定区间的 MonoBehaviour raw data（找 YooAssetSettings 等配置对象）。"""
import io
import pathlib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import UnityPy

P = pathlib.Path(r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\resources.assets")
env = UnityPy.load(io.BytesIO(P.read_bytes()))
lo, hi = 60, 700
rows = []
for obj in env.objects:
    if obj.type.name != "MonoBehaviour":
        continue
    bs = obj.byte_size
    if lo <= bs <= hi:
        try:
            raw = obj.get_raw_data()
        except Exception:  # noqa: BLE001
            continue
        rows.append((obj.path_id, bs, raw))
print("monos_in_range=%d" % len(rows))
for pid, bs, raw in rows[:60]:
    ascii_view = "".join(chr(b) if 32 <= b < 127 else "." for b in raw[:120])
    print("--- pid=%d size=%d" % (pid, bs))
    print("    hex:", raw[:96].hex())
    print("    asc:", ascii_view)
