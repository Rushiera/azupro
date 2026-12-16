# -*- coding: utf-8 -*-
"""asar 解析（Electron pickle 布局：JSON 从 offset 16 起，长度取 offset 12）"""
import struct, re, json, os

Y = r"D:\SteamLibrary\Game\YostarGames"
ROOT = os.path.join(Y, "AZUPRO_JP")
OUT = r"D:\Mau\WorkSpace\azupro\raw\azupro\baseline"
AP = os.path.join(Y, r"AZUPRO_JP_Gamelauncher\resources\app.asar")

with open(AP, "rb") as f:
    buf = f.read(16)
    sz1, sz2, sz3, jlen = struct.unpack("<IIII", buf)
    f.seek(16)
    hdr = f.read(jlen).decode("utf-8", "replace")
base = 16 + jlen
tree = json.loads(hdr)

files = []
def walk(node, prefix):
    for name, item in node.get("files", {}).items():
        p = prefix + "/" + name if prefix else name
        if isinstance(item, dict) and "files" in item:
            walk(item, p)
        else:
            off = item.get("offset")
            files.append({"path": p, "size": int(item.get("size", 0) or 0),
                          "offset": int(off) if off is not None else None})

walk(tree, "")
dest = os.path.join(OUT, "asar")
os.makedirs(dest, exist_ok=True)
extracted = 0
for it in files:
    if it["path"].lower().endswith((".js", ".json", ".yml", ".yaml", ".html", ".txt", ".env", ".mjs", ".cjs")):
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

summary = {"sz": [sz1, sz2, sz3, jlen], "base": base, "file_count": len(files), "extracted": extracted,
           "paths": [f["path"] for f in files][:200]}
with open(os.path.join(OUT, "asar_index.json"), "w", encoding="utf-8") as f:
    json.dump({"files": files, "base": base, "header_sizes": [sz1, sz2, sz3, jlen]}, f, ensure_ascii=False, indent=1)
print(json.dumps(summary, ensure_ascii=False)[:3000])
