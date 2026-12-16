# -*- coding: utf-8 -*-
"""快速版：在非 UnityFS 小文件里找日语文本（bytes 级正则，不做整段解码）。

平假名 U+3041-309F → UTF-8 E3 81 81..9F（含 E3 82 80..9F）
片假名 U+30A0-30FF → E3 82 A0..BF / E3 83 80..BF
判据：hira+kata >= 20 → 文本候选
"""
import os, re, json

RES = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res"
ROOT = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets"
RE_HIRA = re.compile(rb"\xe3\x81[\x81-\xbf]|\xe3\x82[\x80-\x9f]")
RE_KATA = re.compile(rb"\xe3\x82[\xa0-\xbf]|\xe3\x83[\x80-\xbf]")

def score(b):
    return len(RE_HIRA.findall(b)), len(RE_KATA.findall(b))

def scan(d, limit_size=120 * 1024):
    rows = []
    if not os.path.isdir(d):
        return rows
    n = 0
    for name in os.listdir(d):
        p = os.path.join(d, name)
        try:
            sz = os.path.getsize(p)
        except Exception:
            continue
        if sz > limit_size or sz < 16:
            continue
        try:
            b = open(p, "rb").read(limit_size)
        except Exception:
            continue
        if b[:7] == b"UnityFS":
            continue
        n += 1
        h, k = score(b)
        if h + k >= 20:
            rows.append({"pkg": os.path.basename(d), "name": name, "bytes": sz,
                         "hira": h, "kata": k,
                         "head": b.decode("utf-8", "ignore")[:160]})
    print(f"  {os.path.basename(d)}: scanned={n} hit={len(rows)}")
    return rows

def main():
    allrows = []
    for pkg in ("raw_nostreaming_package", "raw_base_package", "static_package", "raw_streaming_package"):
        allrows += scan(os.path.join(RES, pkg))
    allrows.sort(key=lambda r: -(r["hira"] + r["kata"]))
    print("total jp-text files:", len(allrows))
    bypkg = {}
    for r in allrows:
        bypkg[r["pkg"]] = bypkg.get(r["pkg"], 0) + 1
    print("by pkg:", bypkg)
    for r in allrows[:30]:
        print(f"  {r['pkg']}/{r['name']} {r['bytes']}B hira={r['hira']} kata={r['kata']}")
        print("     ", r["head"].replace("\n", " ")[:130])
    with open(r"D:\Mau\WorkSpace\azupro\raw\azupro\run\jp_text_files.json", "w", encoding="utf-8") as f:
        json.dump(allrows, f, ensure_ascii=False, indent=1)
    print("out ok")

main()
