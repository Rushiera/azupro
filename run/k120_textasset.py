# -*- coding: utf-8 -*-
"""从资产文件里取出指定 TextAsset 的正文（按名）。

用法：py-run k120_textasset.py <资产文件> <名字> [输出路径]
判据：打印前若干行 + 总长度；给了输出路径则落盘（UTF-8）。
"""
import os
import sys

import UnityPy

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"
src, want = sys.argv[1], sys.argv[2]
out = sys.argv[3] if len(sys.argv) > 3 else None

env = UnityPy.load(src)
hit = None
for o in env.objects:
    if o.type.name != "TextAsset":
        continue
    try:
        d = o.read()
    except Exception:
        continue
    if d.m_Name == want:
        hit = d
        break

if hit is None:
    print("NOT FOUND %r" % want, flush=True)
    sys.exit(1)

data = hit.m_Script.encode("utf-8", "surrogateescape") if isinstance(hit.m_Script, str) else bytes(hit.m_Script)
print("found=%r bytes=%d" % (want, len(data)), flush=True)
try:
    txt = data.decode("utf-8")
except Exception:
    txt = data.decode("latin-1")
print("---- head 1200 ----", flush=True)
print(txt[:1200], flush=True)
print("---- tail 400 ----", flush=True)
print(txt[-400:], flush=True)
if out:
    with open(out, "w", encoding="utf-8") as f:
        f.write(txt)
    print("written %s (%d chars)" % (out, len(txt)), flush=True)
