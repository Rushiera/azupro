# -*- coding: utf-8 -*-
"""静态改造方案验证：resources.assets 内 URL 等长替换（只生成副本，不动原文件）"""
import os, re, json, shutil

ROOT = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP"
RA = os.path.join(ROOT, r"AzurPromiliaJP_Data\resources.assets")
OUTDIR = r"D:\Mau\WorkSpace\azupro\raw\azupro\patch"
os.makedirs(OUTDIR, exist_ok=True)
OUT = os.path.join(OUTDIR, "resources.assets.patched")

data = bytearray(open(RA, "rb").read())

PORT = 8443
BASE = "http://127.0.0.1:%d" % PORT

TARGETS = [
    "version.azurpromilia.jp",
    "version-back.azurpromilia.jp",
    "client-log.azurpromilia.jp",
    "jp-sdk-api.yostarplat.com",
    "jp-sdk-api-bk.yostarplat.com",
    "sdk-callback.yo-star.com",
    "test-version-all-p3-cn-ob1.manjuu.com",
]

url_re = re.compile(rb'https?://[A-Za-z0-9\-\._~:/?#\[\]@!$&()*+,;=%]{1,200}')

def localize(orig: str) -> str:
    rest = len(orig) - len(BASE)
    if rest < 0:
        return None
    host = orig.split("//", 1)[1].split("/", 1)[0]
    slug = re.sub(r'[^A-Za-z0-9]', '-', host)
    if rest == 0:
        return BASE
    path = "/" + slug
    if len(path) > rest:
        path = path[:rest]
    else:
        path = path + "-" * (rest - len(path))
    return BASE + path

changes = []
for m in url_re.finditer(bytes(data)):
    u = m.group().decode("latin-1")
    host = u.split("//", 1)[1].split("/", 1)[0]
    if host not in TARGETS:
        continue
    nu = localize(u)
    if nu is None or len(nu) != len(u):
        changes.append({"url": u, "error": "length_mismatch", "new": nu})
        continue
    if not (0 <= m.start() < len(data)):
        continue
    data[m.start():m.end()] = nu.encode("latin-1")
    changes.append({"offset": m.start(), "old": u, "new": nu})

open(OUT, "wb").write(bytes(data))

# 验证：大小不变 + appConfig JSON 可解析且长度 3260
res = {
    "orig_size": os.path.getsize(RA),
    "patched_size": os.path.getsize(OUT),
    "changes_count": len(changes),
    "changes": changes,
}
d2 = bytes(data)
i = d2.find(b'{"innerRegionConfig"')
if i >= 0:
    depth = 0; in_str = False; esc = False; end = None
    for j in range(i, len(d2)):
        c = d2[j:j+1]
        if in_str:
            if esc: esc = False
            elif c == b"\\": esc = True
            elif c == b'"': in_str = False
        else:
            if c == b'"': in_str = True
            elif c == b"{": depth += 1
            elif c == b"}":
                depth -= 1
                if depth == 0:
                    end = j + 1; break
    blob = d2[i:end]
    res["appconfig_len"] = len(blob)
    try:
        obj = json.loads(blob.decode("utf-8"))
        res["appconfig_json_ok"] = True
        res["apiUrl_jp"] = obj["outerRegionConfig"]["jp"]["apiUrl"]
        res["apiUrlBack_jp"] = obj["outerRegionConfig"]["jp"]["apiUrlBack"]
    except Exception as e:
        res["appconfig_json_ok"] = False
        res["error"] = str(e)

json.dump(res, open(os.path.join(OUTDIR, "patch_plan.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps(res, ensure_ascii=False, indent=1)[:5000])
