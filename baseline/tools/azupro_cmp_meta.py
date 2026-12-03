# -*- coding: utf-8 -*-
"""AZUPRO_JP vs AzurPromilia — StreamingAssets 元数据对比（文件名 + 大小）"""
import os, json, collections, sys

A = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets"
B = r"D:\SteamLibrary\Game\YostarGames\AzurPromilia\AzurPromilia_Game\AzurPromilia_Data\StreamingAssets"

def scan(root):
    out = {}
    for dirpath, dirnames, filenames in os.walk(root):
        for fn in filenames:
            p = os.path.join(dirpath, fn)
            rel = os.path.relpath(p, root).replace("\\", "/")
            try:
                out[rel] = os.path.getsize(p)
            except OSError:
                out[rel] = -1
    return out

sa = scan(A)
sb = scan(B)

def grp(d):
    g = collections.Counter()
    gb = collections.Counter()
    for rel, sz in d.items():
        top = rel.split("/")[0] if "/" in rel else "(root)"
        g[top] += 1
        gb[top] += max(sz, 0)
    return g, gb

ga, gba = grp(sa)
gb_, gbb = grp(sb)

onlyA = sorted(set(sa) - set(sb))
onlyB = sorted(set(sb) - set(sa))
both = set(sa) & set(sb)
same_size = [r for r in both if sa[r] == sb[r]]
diff_size = [r for r in both if sa[r] != sb[r]]

res = {
    "paths": {"A": A, "B": B},
    "totals": {
        "A_files": len(sa), "A_bytes": sum(max(v,0) for v in sa.values()),
        "B_files": len(sb), "B_bytes": sum(max(v,0) for v in sb.values()),
        "onlyA": len(onlyA), "onlyB": len(onlyB),
        "both": len(both), "both_same_size": len(same_size), "both_diff_size": len(diff_size),
    },
    "top_dirs": {
        "A": {k: {"files": ga[k], "bytes": gba[k]} for k in sorted(ga)},
        "B": {k: {"files": gb_[k], "bytes": gbb[k]} for k in sorted(gb_)},
    },
    "both_same_size_bytes": sum(sa[r] for r in same_size),
    "diff_size_sample": [(r, sa[r], sb[r]) for r in diff_size[:20]],
}

# 非 .r 文件清单（其余小文件，全部列出）
def nonr(d):
    return sorted(r for r in d if not r.endswith(".r"))
res["nonr_A"] = [(r, sa[r]) for r in nonr(sa)]
res["nonr_B"] = [(r, sb[r]) for r in nonr(sb)]

with open(r"D:\Mau\WorkSpace\tools\CatTemp\azupro_cmp_meta.json", "w", encoding="utf-8") as f:
    json.dump(res, f, ensure_ascii=False, indent=1)

# 同名同大小清单另存，供哈希阶段用
with open(r"D:\Mau\WorkSpace\tools\CatTemp\azupro_same_size.txt", "w", encoding="utf-8") as f:
    for r in sorted(same_size):
        f.write(f"{sa[r]}\t{r}\n")

print(json.dumps({k: res[k] for k in ("totals", "both_same_size_bytes")}, ensure_ascii=False, indent=1))
print("top_dirs A:", json.dumps(res["top_dirs"]["A"], ensure_ascii=False))
print("top_dirs B:", json.dumps(res["top_dirs"]["B"], ensure_ascii=False))
print("diff_size_sample:", json.dumps(res["diff_size_sample"], ensure_ascii=False))
