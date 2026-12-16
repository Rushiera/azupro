# -*- coding: utf-8 -*-
"""启动器 asar 解析 + 域名扫描 + 元数据版本文件"""
import struct, re, json, os

Y = r"D:\SteamLibrary\Game\YostarGames"
ROOT = os.path.join(Y, "AZUPRO_JP")
OUT = r"D:\Mau\WorkSpace\azupro\raw\azupro\baseline"
AP = os.path.join(Y, r"AZUPRO_JP_Gamelauncher\resources\app.asar")

res = {}
# 1) asar
asar = {"path": AP, "exists": os.path.exists(AP)}
if asar["exists"]:
    with open(AP, "rb") as f:
        sz1 = struct.unpack("<I", f.read(4))[0]
        sz2 = struct.unpack("<I", f.read(4))[0]
        hdr = f.read(sz2).decode("utf-8", "replace")
        base = 8 + sz2
    tree = json.loads(hdr)
    files = []
    def walk(node, prefix):
        for name, item in node.get("files", {}).items():
            p = prefix + "/" + name if prefix else name
            if isinstance(item, dict) and "files" in item:
                walk(item, p)
            else:
                files.append({"path": p, "size": item.get("size", 0), "offset": item.get("offset")})
    walk(tree, "")
    asar["file_count"] = len(files)
    dest = os.path.join(OUT, "asar")
    os.makedirs(dest, exist_ok=True)
    extracted = 0
    for it in files:
        if it["path"].lower().endswith((".js", ".json", ".yml", ".yaml", ".html", ".txt", ".env")):
            if it["offset"] is None:
                continue
            with open(AP, "rb") as f:
                f.seek(base + it["offset"])
                blob = f.read(it["size"])
            dp = os.path.join(dest, it["path"].replace("/", "\\"))
            os.makedirs(os.path.dirname(dp), exist_ok=True)
            with open(dp, "wb") as g:
                g.write(blob)
            extracted += 1
    asar["extracted"] = extracted
    asar["files"] = [f["path"] for f in files][:300]
res["asar"] = asar

# 2) 扫 asar 提取的 js 找域名
url_re = re.compile(r'(?:https?|wss?)://[A-Za-z0-9\-\._~:/?#\[\]@!$&()*+,;=%]{4,200}')
dom_re = re.compile(r'\b[a-z][a-z0-9\-]{1,62}(?:\.[a-z0-9\-]{1,62}){1,5}\.(?:com|net|org|jp|cn|io|gg|co|tv|app|games|tech|dev|xyz|top|site|online|cloud|me|info|biz|cc|su|ru|kr|tw|hk|sg|uk|de|fr|eu|us|asia)\b', re.I)
BAD = (".dll", ".exe", ".json", ".dat", ".pak", ".assets", ".rs", ".bytes", ".txt", ".png", ".jpg", ".wav", ".bank", ".bundle", ".ress", ".manifest", ".meta", ".xml", ".log", ".cfg", ".ini", ".sys", ".bin", ".so", ".map")
hits = {}
for dp, dn, fns in os.walk(os.path.join(OUT, "asar")):
    for fn in fns:
        p = os.path.join(dp, fn)
        try:
            with open(p, "r", encoding="utf-8", errors="replace") as f:
                s = f.read()
        except OSError:
            continue
        rel = os.path.relpath(p, os.path.join(OUT, "asar"))
        us = sorted(set(u for u in url_re.findall(s) if len(u) < 220))
        ds = set()
        for d in dom_re.findall(s):
            dl = d.lower()
            if any(dl.endswith(b) or b in dl for b in BAD):
                continue
            if dl in ("w3.org", "schemas.microsoft.com", "electronjs.org", "github.com", "npmjs.com"):
                continue
            ds.add(dl)
        if us or ds:
            hits[rel] = {"urls": us[:60], "domains": sorted(ds)[:60]}
res["asar_domains"] = hits

# 3) OriginalMetaVersions 头
mv = {}
mvdir = os.path.join(ROOT, r"AzurPromiliaJP_Data\StreamingAssets\OriginalMetaVersions")
for fn in sorted(os.listdir(mvdir)):
    p = os.path.join(mvdir, fn)
    with open(p, "rb") as f:
        head = f.read(64)
    mv[fn] = {"size": os.path.getsize(p), "head_hex": head.hex(), "head_txt": head.decode("latin-1", "replace")}
res["meta_versions"] = mv

with open(os.path.join(OUT, "azupro_static_stage2.json"), "w", encoding="utf-8") as f:
    json.dump(res, f, ensure_ascii=False, indent=1)

print(json.dumps({k: res["asar"].get(k) for k in ("exists", "file_count", "extracted")}, ensure_ascii=False))
print("=== asar files ===")
for f in res["asar"].get("files", [])[:80]:
    print(" ", f)
print("=== domain hits ===")
for k, v in hits.items():
    print("##", k)
    for u in v["urls"][:20]:
        print("   U", u)
    for d in v["domains"][:30]:
        print("   D", d)
print("=== meta versions ===")
for k, v in mv.items():
    print(" ", k, v["size"], v["head_hex"][:48])
