# -*- coding: utf-8 -*-
"""按 YooAsset manifest 的「u16 LE 长度 + UTF-8」编码提取全部字符串，搜目标 asset path。

依据（本轮实测）：manifest 头 = `4f4f59`("OOY") + `00` + u16-len "2.3.1" + ... +
                  u16-len "RawFileBuildPipeline" + u16-len "raw_streaming_package" + ...
⇒ 字符串编码确定是 **u16 LE length + UTF-8**。

用法：py-run manifest_strings2.py [关键字...]
产物：run/manifest_strings_<pkg>.txt
判据：命中 `Config/NewTableMMap/table_data.bytes` ⇒ 表文件在本包（可定位 hash 名）；
      全部 manifest 都不含 ⇒ 表文件确实不随包。
"""
import glob
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\.res"
KWS = sys.argv[1:] or ["NewTableMMap", "table_data", "Config/"]
OUTDIR = r"D:\Mau\WorkSpace\azupro\raw\azupro\run"


def extract(b):
    """逐字节滑动扫 u16-len + UTF-8 串（不跳跃，避免误判导致错位）。"""
    out = []
    n = len(b)
    for i in range(0, n - 2):
        ln = b[i] | (b[i + 1] << 8)
        if 8 <= ln <= 1000 and i + 2 + ln <= n:
            seg = b[i + 2:i + 2 + ln]
            if all(32 <= c < 127 for c in seg):   # 只收纯 ASCII（path 多为 ASCII）
                out.append((i, seg.decode("ascii")))
    return out


for f in sorted(glob.glob(os.path.join(ROOT, "*_package", "ManifestFiles", "0release_*.bytes"))):
    tag = os.path.basename(os.path.dirname(os.path.dirname(f)))
    b = open(f, "rb").read()
    strs = extract(b)
    outp = os.path.join(OUTDIR, "manifest_strings_%s.txt" % tag)
    with open(outp, "w", encoding="utf-8") as o:
        for off, s in strs:
            o.write("%d\t%s\n" % (off, s))
    print("\n==== %s  %d B  strings=%d  -> %s" % (tag, len(b), len(strs), os.path.basename(outp)), flush=True)
    # 前缀分布
    from collections import Counter
    c = Counter(s.split("/")[0] for _, s in strs if "/" in s)
    print("  含 / 的串前缀:", dict(c.most_common(10)), flush=True)
    for kw in KWS:
        hits = [(off, s) for off, s in strs if kw in s]
        print("  kw=%-14r hits=%d" % (kw, len(hits)), flush=True)
        for off, s in hits[:12]:
            print("     @%-9d %s" % (off, s[:140]), flush=True)
