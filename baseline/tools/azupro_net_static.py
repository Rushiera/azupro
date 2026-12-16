# -*- coding: utf-8 -*-
"""静态域名/URL 取证：扫描日服客户端字符串面"""
import re, os, json

ROOT = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP"
FILES = [
    "AzurPromiliaJP.exe",
    "AzurPromiliaJPBase.dll",
    "GameAssembly.dll",
    "UnityPlayer.dll",
    "baselib.dll",
    "game-launcher-config.json",
    "manifest.json",
    "AZUPRO_JP_Gamelauncher/resources/app.asar",
    "AzurPromiliaJP_Data/app.info",
    "AzurPromiliaJP_Data/boot.config",
    "AzurPromiliaJP_Data/RuntimeInitializeOnLoads.json",
    "AzurPromiliaJP_Data/ScriptingAssemblies.json",
]

url_re = re.compile(rb'(?:https?|wss?)://[A-Za-z0-9\-\._~:/?#\[\]@!$&()*+,;=%]{4,200}')
dom_re = re.compile(rb'\b[a-zA-Z0-9][a-zA-Z0-9\-]{0,62}(?:\.[a-zA-Z0-9\-]{1,62}){1,6}\b')
TLD_OK = {"com","net","org","jp","cn","io","gg","co","tv","app","games","tech","dev",
          "xyz","top","site","online","cloud","me","info","biz","pw","cc","su","ru",
          "kr","tw","hk","sg","uk","de","fr","eu","us","asia","mobi","pro","name"}
BAD_EXT = {"dll","exe","json","dat","pak","assets","rs","bytes","txt","png","jpg","jpeg",
           "wav","bank","bundle","ress","manifest","meta","xml","log","cfg","ini","sys",
           "tmp","bak","old","new","bin","so","lib","obj","pdb","ico","bmp","tga","mat",
           "prefab","unity3d","anim","controller","shader","cs","dds","ktx","astc","mp4",
           "webm","usm","acb","awb","cpk","ttf","otf","csv","yaml","yml","html","js","css"}
KEY = re.compile(rb'^(?:\w{0,6}\.)?(?:yostar|azur|promilia|blue|star|grpc|api|gateway|'
                 rb'login|account|auth|sdk|dmm|steam|mihoyo|hypergryph|bilibili|'
                 rb'akamai|cloudfront|aliyun|tencent|netease|bytedance|qcloud)', re.I)

report = {}
for rel in FILES:
    p = os.path.join(ROOT, rel.replace("/", "\\"))
    if not os.path.exists(p):
        report[rel] = {"missing": True}
        continue
    try:
        with open(p, "rb") as f:
            data = f.read()
    except OSError as e:
        report[rel] = {"error": str(e)}
        continue
    urls = sorted({u.decode("latin-1") for u in url_re.findall(data) if len(u) < 220})
    doms = set()
    for m in dom_re.findall(data):
        s = m.decode("latin-1").lower()
        parts = s.split(".")
        if len(parts) < 2:
            continue
        tld = parts[-1]
        if tld not in TLD_OK:
            continue
        if any(x in BAD_EXT for x in parts[1:]):
            continue
        if len(s) > 80:
            continue
        doms.add(s)
    keydoms = sorted(d for d in doms if KEY.search(d.encode()))
    report[rel] = {
        "size": len(data),
        "urls": urls[:120],
        "url_count": len(urls),
        "domain_count": len(doms),
        "key_domains": keydoms[:200],
    }

out = r"D:\Mau\WorkSpace\azupro\raw\azupro\baseline\azupro_net_static.json"
with open(out, "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=1)

print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk in ("size","url_count","domain_count")} for k, v in report.items()}, ensure_ascii=False, indent=1))
print("=== key domains by file ===")
for k, v in report.items():
    if v.get("key_domains"):
        print("##", k)
        for d in v["key_domains"][:60]:
            print("  ", d)
print("=== urls by file ===")
for k, v in report.items():
    if v.get("urls"):
        print("##", k)
        for u in v["urls"][:40]:
            print("  ", u)
