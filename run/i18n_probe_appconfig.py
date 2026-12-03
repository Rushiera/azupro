# -*- coding: utf-8 -*-
"""只读探针：定位 resources.assets 里的 appConfig TextAsset + 测「不修改 round-trip」字节保真度。
不改磁盘任何文件（save 只在内存里做对比）。"""
import hashlib
import pathlib

import UnityPy

P = pathlib.Path(r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\resources.assets")
raw = P.read_bytes()
print("orig size=%d sha=%s" % (len(raw), hashlib.sha256(raw).hexdigest()[:16]))

env = UnityPy.load(str(P))
print("files:", list(env.files.keys()))
objs = env.objects
print("objects:", len(objs))

n_ta = 0
hit = None
for obj in objs:
    if obj.type.name != "TextAsset":
        continue
    n_ta += 1
    d = obj.read()
    s = d.m_Script
    if hit is None and ("platformAppSecret" in s or "outerRegionConfig" in s):
        hit = (obj, d, s)

print("textassets:", n_ta, "hit:", hit is not None)
if hit:
    obj, d, s = hit
    print("hit path_id=%d name=%r len=%d" % (obj.path_id, d.m_Name, len(s)))
    i = s.find('"language"')
    print("off_in_script=%d (find=%d)" % (i if i >= 0 else -1, i))
    if i >= 0:
        print("ctx:", repr(s[max(0, i - 80):i + 160]))
    j = s.find('"supportedLanguage"')
    if j >= 0:
        print("ctx2:", repr(s[j:j + 60]))

blob = env.file.save()
print("rt size=%d sha=%s" % (len(blob), hashlib.sha256(blob).hexdigest()[:16]))
print("same_bytes=", blob == raw)
if blob != raw:
    print("delta_bytes=%+d" % (len(blob) - len(raw)))
    n = min(len(blob), len(raw))
    first = -1
    for k in range(n):
        if blob[k] != raw[k]:
            first = k
            break
    print("first_diff_off=", first)
