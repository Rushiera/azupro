# -*- coding: utf-8 -*-
"""改造可行性静态侦察：resources.assets 结构 / manifest 条目 / 包校验面"""
import os, json, struct

ROOT = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP"
OUT = r"D:\Mau\WorkSpace\azupro\raw\azupro\baseline"
RA = os.path.join(ROOT, r"AzurPromiliaJP_Data\resources.assets")
res = {}

# 1) appConfig 在文件中的结构上下文
data = open(RA, "rb").read()
i = data.find(b'{"innerRegionConfig"')
res["appconfig_offset"] = i
res["before_hex"] = data[max(0, i-64):i].hex()
res["after_tail"] = None
# JSON 末尾
depth = 0; in_str = False; esc = False; end = None
for j in range(i, len(data)):
    c = data[j:j+1]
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
                end = j + 1
                break
res["appconfig_end"] = end
res["json_len"] = end - i
res["after_tail"] = data[end:end+64].hex()

# 2) manifest 里 resources.assets / Data 文件条目
mf = json.load(open(os.path.join(ROOT, "manifest.json"), encoding="utf-8"))
files = mf.get("files", [])
res["manifest_ra"] = [f for f in files if "resources.assets" in f.get("path", "")]
res["manifest_data_hits"] = [f["path"] for f in files if f.get("path", "").startswith("/AzurPromiliaJP_Data")][:30]
res["manifest_data_count"] = sum(1 for f in files if f.get("path", "").startswith("/AzurPromiliaJP_Data"))

# 3) .hash / .version 内容
hits = {}
for sub in ("default_package", "raw_streaming_package", "raw_nostreaming_package", "raw_base_package", "static_package"):
    d = os.path.join(ROOT, r"AzurPromiliaJP_Data\StreamingAssets\.res", sub)
    if not os.path.isdir(d):
        continue
    for fn in os.listdir(d):
        if fn.endswith((".hash", ".version")):
            p = os.path.join(d, fn)
            sz = os.path.getsize(p)
            blob = open(p, "rb").read()
            hits[sub + "/" + fn] = {"size": sz, "hex": blob[:64].hex(), "txt": blob[:120].decode("latin-1", "replace")}
res["hash_version_files"] = hits

json.dump(res, open(os.path.join(OUT, "azupro_static_patch_probe.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps(res, ensure_ascii=False, indent=1)[:6000])
