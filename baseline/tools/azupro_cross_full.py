# -*- coding: utf-8 -*-
"""补齐跨名候选（含 <=256KB 小文件）+ 全量对比"""
import os, json, hashlib, time

A = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets"
B = r"D:\SteamLibrary\Game\YostarGames\AzurPromilia\AzurPromilia_Game\AzurPromilia_Data\StreamingAssets"

def md5(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        while True:
            b = f.read(8 << 20)
            if not b:
                break
            h.update(b)
    return h.hexdigest()

def scan(root):
    d = {}
    for dp, dn, fns in os.walk(root):
        for fn in fns:
            p = os.path.join(dp, fn)
            rel = os.path.relpath(p, root).replace("\\", "/")
            try:
                d[rel] = os.path.getsize(p)
            except OSError:
                d[rel] = -1
    return d

sa = scan(A); sb = scan(B)
onlyA = set(sa) - set(sb); onlyB = set(sb) - set(sa)

# 已有 big 文件的 hash
def load(p):
    d = {}
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            for ln in f:
                try:
                    o = json.loads(ln)
                    d[o["rel"]] = (o["size"], o["md5"])
                except Exception:
                    pass
    return d

da = load(r"D:\Mau\WorkSpace\tools\CatTemp\azupro_candA_md5.jsonl")
db = load(r"D:\Mau\WorkSpace\tools\CatTemp\azupro_candB_md5.jsonl")

# 小文件补齐（全部 only 侧文件里 size 重叠的，剩下没算的）
sizesB = set(sb[r] for r in onlyB)
sizesA = set(sa[r] for r in onlyA)
smallA = [r for r in onlyA if sa[r] in sizesB and r not in da]
smallB = [r for r in onlyB if sb[r] in sizesA and r not in db]

for rel in smallA:
    da[rel] = (sa[rel], md5(os.path.join(A, rel.replace("/", "\\"))))
for rel in smallB:
    db[rel] = (sb[rel], md5(os.path.join(B, rel.replace("/", "\\"))))

ha = {}
for rel, (sz, hh) in da.items():
    ha.setdefault(hh, []).append((rel, sz))

cross = []
for rel, (sz, hh) in db.items():
    if hh in ha:
        cross.append({"b": rel, "sizeB": sz, "md5": hh, "a_list": ha[hh]})

with open(r"D:\Mau\WorkSpace\tools\CatTemp\azupro_cross_full.json", "w", encoding="utf-8") as f:
    json.dump(cross, f, ensure_ascii=False, indent=1)

print(json.dumps({
    "candA_total": len(da), "candB_total": len(db),
    "smallA_hashed": len(smallA), "smallB_hashed": len(smallB),
    "cross_matches": len(cross),
    "cross_bytes_B": sum(c["sizeB"] for c in cross),
}, ensure_ascii=False, indent=1))
print(json.dumps(cross[:5], ensure_ascii=False, indent=1))
