# -*- coding: utf-8 -*-
"""xLua 线索 + manifest 结构"""
import re, json

ROOT = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP"
RA = ROOT + r"\AzurPromiliaJP_Data\resources.assets"
OUT = r"D:\Mau\WorkSpace\azupro\raw\azupro\baseline"

data = open(RA, "rb").read()
res = {}

# 1) tdr.lua 上下文
i = data.find(b"tdr.lua")
ctxs = []
if i >= 0:
    a = max(0, i - 600); b = min(len(data), i + 1200)
    seg = data[a:b]
    txt = "".join(chr(c) if 32 <= c < 127 else ("." if c < 32 else "?") for c in seg)
    ctxs.append({"offset": i, "ctx": txt})
res["tdr_lua"] = ctxs

# 2) lua 源码特征计数
pats = {
    "dofile": len(re.findall(rb'dofile\s*\(', data)),
    "require_lua": len(re.findall(rb'require\s*\(?["\']', data)),
    "local_function": len(re.findall(rb'local\s+function\s', data)),
    "function_def": len(re.findall(rb'\nfunction\s+\w+\s*\(', data)),
    "lua_comment": len(re.findall(rb'--\[\[', data)),
    "AssetBundle": len(re.findall(rb'AssetBundle', data)),
}
res["lua_features"] = pats

# 3) 前 15 个 function 定义的上下文（判断是不是 lua 源码）
funcs = []
for m in re.finditer(rb'\nfunction\s+\w+\s*\(', data):
    a = max(0, m.start() - 80); b = min(len(data), m.end() + 300)
    seg = data[a:b]
    txt = "".join(chr(c) if 32 <= c < 127 else ("." if c < 32 else "?") for c in seg)
    funcs.append({"offset": m.start(), "ctx": txt})
    if len(funcs) >= 12:
        break
res["funcs"] = funcs

# 4) manifest 结构
mf = json.load(open(ROOT + r"\manifest.json", encoding="utf-8"))
files = mf.get("files", [])
res["manifest"] = {
    "keys": list(mf.keys()),
    "name": mf.get("name"), "version": mf.get("version"), "basis": mf.get("basis"),
    "file_count": len(files),
    "sample": files[:3],
    "has_r": sum(1 for f in files if f.get("path", "").endswith(".r")),
    "has_streaming": sum(1 for f in files if "StreamingAssets" in f.get("path", "")),
}

json.dump(res, open(OUT + r"\azupro_lua_manifest.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps({k: res[k] for k in ("lua_features", "manifest")}, ensure_ascii=False, indent=1))
print("=== tdr.lua ctx ===")
for c in ctxs:
    print(c["ctx"][:1200])
print("=== funcs ===")
for f in funcs[:6]:
    print("---", f["offset"])
    print(f["ctx"][:350])
