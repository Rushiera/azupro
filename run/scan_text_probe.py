# -*- coding: utf-8 -*-
"""扫描两服 .r bundle 的头字节形态 + 两服 catalog 差集，定位「文本表候选」。

判据：
  1. magic 聚类 → 判断 bundle 封装形态（UnityFS / 自定义头 / 加密）
  2. only_jp / only_cn 的 <2 MB 小文件 → 文本表候选池
输出：workspace:azupro/raw/azupro/run/textprobe1.json  + 控制台摘要
"""
import os, sys, json, collections

JP = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res"
CN = r"D:\SteamLibrary\Game\YostarGames\AzurPromilia\AzurPromilia_Game\AzurPromilia_Data\StreamingAssets\.res"
PKGS = ["default_package", "raw_base_package", "raw_nostreaming_package",
        "raw_streaming_package", "static_package"]

def read_head(p, n=16):
    try:
        with open(p, "rb") as f:
            return f.read(n)
    except Exception:
        return b""

def scan(root):
    out = {"root": root, "pkgs": {}, "magic": collections.Counter(),
           "samples": collections.defaultdict(list), "files": {}}
    if not os.path.isdir(root):
        out["error"] = "missing"
        return out
    for pkg in PKGS:
        d = os.path.join(root, pkg)
        if not os.path.isdir(d):
            continue
        n = 0
        total = 0
        buckets = collections.Counter()
        for name in os.listdir(d):
            if not name.lower().endswith(".r"):
                continue
            p = os.path.join(d, name)
            try:
                sz = os.path.getsize(p)
            except Exception:
                continue
            n += 1
            total += sz
            out["files"][name] = sz
            if sz < 100 * 1024:
                buckets["<100K"] += 1
            elif sz < 1024 * 1024:
                buckets["100K-1M"] += 1
            elif sz < 10 * 1024 * 1024:
                buckets["1M-10M"] += 1
            else:
                buckets[">10M"] += 1
            if n <= 3:
                pass
        out["pkgs"][pkg] = {"files": n, "bytes": total, "sizeBuckets": dict(buckets)}
        # magic 采样（每包前 200 个）
        for name in list(os.listdir(d))[:200]:
            if not name.lower().endswith(".r"):
                continue
            h = read_head(os.path.join(d, name))
            key = h[:8].hex()
            out["magic"][key] += 1
            if len(out["samples"][key]) < 3:
                out["samples"][key].append(f"{pkg}/{name}")
    return out

def main():
    jp = scan(JP)
    cn = scan(CN)
    only_jp = sorted(set(jp["files"]) - set(cn["files"]))
    only_cn = sorted(set(cn["files"]) - set(jp["files"]))
    res = {
        "jp": jp, "cn": cn,
        "diff": {
            "only_jp_count": len(only_jp),
            "only_cn_count": len(only_cn),
            "only_jp_small2m": [{"name": n, "bytes": jp["files"][n]} for n in only_jp if jp["files"][n] < 2 * 1024 * 1024][:60],
            "only_cn_small2m": [{"name": n, "bytes": cn["files"][n]} for n in only_cn if cn["files"][n] < 2 * 1024 * 1024][:60],
        },
    }
    outp = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\textprobe1.json"
    with open(outp, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print("=== JP pkgs ===")
    for k, v in jp["pkgs"].items():
        print(f"  {k}: {v['files']} files / {v['bytes']/1e9:.2f} GB / {v['sizeBuckets']}")
    print("=== CN pkgs ===")
    for k, v in cn["pkgs"].items():
        print(f"  {k}: {v['files']} files / {v['bytes']/1e9:.2f} GB / {v['sizeBuckets']}")
    print("=== JP magic top ===")
    for k, c in jp["magic"].most_common(6):
        print(f"  {k} x{c}  e.g. {jp['samples'][k]}")
    print("=== CN magic top ===")
    for k, c in cn["magic"].most_common(6):
        print(f"  {k} x{c}  e.g. {cn['samples'][k]}")
    print(f"=== only_jp={len(only_jp)} only_cn={len(only_cn)} ===")
    print(f"out={outp}")

main()
