# -*- coding: utf-8 -*-
"""看 YooAsset manifest 里的 asset path 风格，并搜 Config/ 下的全部条目。

问题：`TableMgr.GetMMapStream` 走 `AzurAssets.LoadRawFileSync("Config/NewTableMMap/table_data.bytes")`
      （= YooAsset raw file），但 default/raw_* 的 ManifestFiles 里搜 `table_data` 0 命中。
      需要确认 manifest 里 path 的实际写法（是否带前缀 / 是否只有 bundle 名）。

用法：py-run manifest_paths.py
判据：能报出 manifest 中 path 前缀分布 + 含 Config 的条目（若有 table_data 即定位成功）。
"""
import glob
import os
import re
import sys
from collections import Counter

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\.res"
STR = re.compile(rb"[\x20-\x7e]{6,}")

for f in sorted(glob.glob(os.path.join(ROOT, "*_package", "ManifestFiles", "0release_*.bytes"))):
    b = open(f, "rb").read()
    tag = os.path.basename(os.path.dirname(os.path.dirname(f)))
    strs = [m.group(0).decode("ascii", "replace") for m in STR.finditer(b)]
    print("\n==== %s  %d B  strings=%d ====" % (tag, len(b), len(strs)), flush=True)
    c = Counter()
    for s in strs:
        head = s.split("/")[0]
        c[head] += 1
    print("  前缀分布:", dict(c.most_common(12)), flush=True)
    # 含 Config 的条目
    cfg = [s for s in strs if "Config/" in s or s.startswith("Config")]
    print("  含 'Config/' 的串 %d 条" % len(cfg), flush=True)
    for s in cfg[:25]:
        print("     %s" % s[:150], flush=True)
    # 含 .bytes 的条目
    byt = [s for s in strs if s.endswith(".bytes") or ".bytes" in s]
    print("  含 '.bytes' 的串 %d 条" % len(byt), flush=True)
    for s in byt[:20]:
        print("     %s" % s[:150], flush=True)
