# -*- coding: utf-8 -*-
"""看非 UnityFS 小文件的实际形态（hexdump 头 48 字节）——判断 TD 表/文本文件是压缩、加密还是二进制。

采样：raw_nostreaming 最小/中位/最大各若干；raw_streaming 中 magic 非 UnityFS 的若干。
"""
import os, json

RES = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res"

def sample(pkg, n=14):
    d = os.path.join(RES, pkg)
    items = []
    for name in os.listdir(d):
        p = os.path.join(d, name)
        try:
            sz = os.path.getsize(p)
        except Exception:
            continue
        items.append((sz, name, p))
    items.sort()
    picks = items[:3] + items[len(items)//2:len(items)//2+3] + items[-3:]
    out = []
    for sz, name, p in picks:
        b = open(p, "rb").read(48)
        out.append({"pkg": pkg, "name": name, "bytes": sz,
                    "hex": b.hex(), "ascii": "".join(chr(c) if 32 <= c < 127 else "." for c in b)})
    return out

def sample_stream():
    """raw_streaming 里挑 magic 不是 UnityFS 的"""
    d = os.path.join(RES, "raw_streaming_package")
    out = []
    cnt = 0
    for name in os.listdir(d):
        p = os.path.join(d, name)
        try:
            b = open(p, "rb").read(48)
        except Exception:
            continue
        if b[:7] == b"UnityFS":
            continue
        out.append({"pkg": "raw_streaming_package", "name": name, "bytes": os.path.getsize(p),
                    "hex": b.hex(), "ascii": "".join(chr(c) if 32 <= c < 127 else "." for c in b)})
        cnt += 1
        if cnt >= 12:
            break
    return out

rows = sample("raw_nostreaming_package") + sample("raw_base_package") + sample_stream()
for r in rows:
    print(f"{r['pkg']}/{r['name']} {r['bytes']}B")
    print("   hex:", r["hex"])
    print("   asc:", r["ascii"])
with open(r"D:\Mau\WorkSpace\azupro\raw\azupro\run\raw_file_shapes.json", "w", encoding="utf-8") as f:
    json.dump(rows, f, ensure_ascii=False, indent=1)
print("out ok")
