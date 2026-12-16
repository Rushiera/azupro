# -*- coding: utf-8 -*-
"""启动器 API 路径 + 启动游戏参数 + 资源/程序集熵分析"""
import os, re, json, math

BASE = r"D:\Mau\WorkSpace\azupro\raw\azupro\baseline\asar"
ROOT = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP"
OUT = r"D:\Mau\WorkSpace\azupro\raw\azupro\baseline"

idx = os.path.join(BASE, r"out\main\index.js")
with open(idx, "r", encoding="utf-8", errors="replace") as f:
    s = f.read()

paths = sorted(set(re.findall(r'["\'](/api/[A-Za-z0-9/_\-\.]{2,80})["\']', s)))
kw_paths = sorted(set(re.findall(r'["\'](/(?:v\d|api|launcher|game|version|update|notice|config)[A-Za-z0-9/_\-\.]{0,80})["\']', s)))
spawns = []
for m in re.finditer(r'\.exe|spawn\(|execFile\(|child_process|--start|start=|-start', s):
    a = max(0, m.start() - 120)
    b = min(len(s), m.end() + 180)
    spawns.append(s[a:b].replace("\n", "\\n"))
    if len(spawns) >= 12:
        break

# 熵
def entropy(path, offset=0, length=8 << 20):
    with open(path, "rb") as f:
        f.seek(offset)
        data = f.read(length)
    if not data:
        return None
    cnt = [0] * 256
    for b in data:
        cnt[b] += 1
    n = len(data)
    e = 0.0
    for c in cnt:
        if c:
            p = c / n
            e -= p * math.log2(p)
    return round(e, 3)

ga = os.path.join(ROOT, "GameAssembly.dll")
base_dll = os.path.join(ROOT, "AzurPromiliaJPBase.dll")
res = {
    "api_paths": paths[:200],
    "kw_paths": kw_paths[:200],
    "spawn_ctx": spawns,
    "entropy": {
        "GameAssembly.il2cpp(off=22859264)": entropy(ga, 22859264),
        "GameAssembly.text(off=1024)": entropy(ga, 1024),
        "Base.tvm0(off=7546880)": entropy(base_dll, 7546880, 4 << 20),
        "Base.text(off=1024)": entropy(base_dll, 1024, 2 << 20),
    },
}

# BuildinCatalog 头部
bc = os.path.join(ROOT, r"AzurPromiliaJP_Data\StreamingAssets\.res\default_package\BuildinCatalog.json")
with open(bc, "rb") as f:
    res["buildin_catalog_head"] = f.read(1200).decode("utf-8", "replace")

# resources.assets 扫 URL
ra = os.path.join(ROOT, r"AzurPromiliaJP_Data\resources.assets")
with open(ra, "rb") as f:
    data = f.read()
url_re = re.compile(rb'(?:https?|wss?)://[A-Za-z0-9\-\._~:/?#\[\]@!$&()*+,;=%]{4,160}')
res["resources_assets_urls"] = sorted({u.decode("latin-1") for u in url_re.findall(data)})[:60]

with open(os.path.join(OUT, "azupro_static_stage3.json"), "w", encoding="utf-8") as f:
    json.dump(res, f, ensure_ascii=False, indent=1)

print("api_paths:", json.dumps(res["api_paths"][:80], ensure_ascii=False))
print("kw_paths:", json.dumps(res["kw_paths"][:80], ensure_ascii=False))
print("entropy:", json.dumps(res["entropy"], ensure_ascii=False))
print("buildin_catalog_head:", res["buildin_catalog_head"][:600])
print("resources_assets_urls:", json.dumps(res["resources_assets_urls"][:30], ensure_ascii=False))
print("=== spawn ctx ===")
for x in res["spawn_ctx"][:8]:
    print("---", x[:400])
