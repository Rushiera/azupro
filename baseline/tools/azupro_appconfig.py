# -*- coding: utf-8 -*-
"""从 resources.assets 提取完整 appConfig JSON"""
import json, re

P = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\resources.assets"
OUT = r"D:\Mau\WorkSpace\azupro\raw\azupro\baseline\appConfig.json"

data = open(P, "rb").read()
i = data.find(b'{"innerRegionConfig"')
if i < 0:
    print("NOT FOUND")
    raise SystemExit(1)

# 括号配对（考虑字符串内转义）
depth = 0
in_str = False
esc = False
end = None
for j in range(i, min(len(data), i + 400000)):
    c = data[j:j+1]
    if in_str:
        if esc:
            esc = False
        elif c == b"\\":
            esc = True
        elif c == b'"':
            in_str = False
    else:
        if c == b'"':
            in_str = True
        elif c == b"{":
            depth += 1
        elif c == b"}":
            depth -= 1
            if depth == 0:
                end = j + 1
                break

blob = data[i:end]
txt = blob.decode("utf-8", "replace")
try:
    obj = json.loads(txt)
    json.dump(obj, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("OK json", len(txt), "chars")
    print(json.dumps(obj, ensure_ascii=False, indent=1)[:6000])
except Exception as e:
    open(OUT + ".raw.txt", "w", encoding="utf-8").write(txt)
    print("PARSE_FAIL", e, "len", len(txt))
    print(txt[:3000])
