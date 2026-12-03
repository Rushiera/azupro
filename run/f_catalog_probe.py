import json
import os
import sys

BASE = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res"

def summarize(pkg):
    p = os.path.join(BASE, pkg, "BuildinCatalog.json")
    if not os.path.exists(p):
        print(f"[{pkg}] json missing")
        return
    d = json.load(open(p, encoding="utf-8"))
    print(f"=== {pkg} ===")
    print("top keys:", list(d.keys()))
    for k, v in d.items():
        if k != "Wrappers":
            print(f"  {k} = {v!r}")
    w = d.get("Wrappers") or []
    print("wrappers:", len(w))
    if w:
        print("wrapper keys:", list(w[0].keys()))
        # 字段取值分布（前 5 个字段）
        for key in w[0].keys():
            vals = [x.get(key) for x in w[:2000]]
            uniq = len(set(map(str, vals)))
            print(f"  {key}: uniq_in_first2000={uniq} sample={vals[0]!r}")
        # 扩展名分布
        from collections import Counter
        ext = Counter(os.path.splitext(x.get("FileName", ""))[1] for x in w)
        print("  ext:", dict(ext))
    # bytes 头
    b = os.path.join(BASE, pkg, "BuildinCatalog.bytes")
    if os.path.exists(b):
        raw = open(b, "rb").read(64)
        print("bytes head:", raw[:48].hex())
        print("bytes size:", os.path.getsize(b))
    for other in ("BuildinCatalog.hash", "BuildinCatalog.version"):
        q = os.path.join(BASE, pkg, other)
        if os.path.exists(q):
            print(f"{other}: {open(q, 'rb').read(128)!r}")

for pkg in sys.argv[1:] or ["default_package"]:
    summarize(pkg)
