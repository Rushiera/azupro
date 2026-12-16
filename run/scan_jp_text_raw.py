# -*- coding: utf-8 -*-
"""在「非 UnityFS 的小资源文件」里找日语文本（不需要解 bundle）。

面：
  raw_streaming_package（26863 个，多数 <100K）
  raw_nostreaming_package（3960 个，几乎全 <100K）
  StreamingAssets 根的两个 json
判据：UTF-8 可解码片段里的平假名/片假名计数 > 20 → 记为文本候选；输出 top 40 + 样本片段。
"""
import os, json, collections

RES = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res"
ROOT = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets"

def jp_score(b: bytes):
    """返回 (hira, kata, cjk) 计数。"""
    h = k = c = 0
    for ch in b.decode("utf-8", "ignore"):
        o = ord(ch)
        if 0x3041 <= o <= 0x309F:
            h += 1
        elif 0x30A0 <= o <= 0x30FF:
            k += 1
        elif 0x4E00 <= o <= 0x9FFF:
            c += 1
    return h, k, c

def scan_dir(d, limit_size=400 * 1024):
    rows = []
    if not os.path.isdir(d):
        return rows
    for name in os.listdir(d):
        p = os.path.join(d, name)
        try:
            sz = os.path.getsize(p)
        except Exception:
            continue
        if sz > limit_size or sz < 16:
            continue
        try:
            b = open(p, "rb").read()
        except Exception:
            continue
        if b[:7] == b"UnityFS":
            continue
        h, k, c = jp_score(b)
        if h + k >= 20:
            rows.append({"pkg": os.path.basename(d), "name": name, "bytes": sz,
                         "hira": h, "kata": k, "cjk": c,
                         "head": b.decode("utf-8", "ignore")[:200]})
    return rows

def main():
    allrows = []
    for pkg in ("raw_streaming_package", "raw_nostreaming_package", "raw_base_package", "static_package"):
        r = scan_dir(os.path.join(RES, pkg))
        print(f"{pkg}: jp-text files={len(r)}")
        allrows += r
    # 根 json
    for name in os.listdir(ROOT):
        p = os.path.join(ROOT, name)
        if os.path.isfile(p) and os.path.getsize(p) < 4 * 1024 * 1024:
            b = open(p, "rb").read()
            h, k, c = jp_score(b)
            if h + k >= 20:
                allrows.append({"pkg": "(root)", "name": name, "bytes": len(b), "hira": h, "kata": k, "cjk": c,
                                "head": b.decode("utf-8", "ignore")[:200]})
    allrows.sort(key=lambda r: -(r["hira"] + r["kata"]))
    print("total jp-text files:", len(allrows))
    for r in allrows[:40]:
        print(f"  {r['pkg']}/{r['name']} {r['bytes']}B hira={r['hira']} kata={r['kata']} cjk={r['cjk']}")
        print("     ", r["head"].replace("\n", " ")[:140])
    with open(r"D:\Mau\WorkSpace\azupro\raw\azupro\run\jp_text_files.json", "w", encoding="utf-8") as f:
        json.dump(allrows, f, ensure_ascii=False, indent=1)
    print("out ok")

main()
