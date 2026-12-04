# -*- coding: utf-8 -*-
"""UnityPy 只读：dump globalgamemanagers 里 PlayerSettings 的 typtree，
找 UnityCN 的 bundle 加密 key（构建期写入的字段）。

判据：出现 16 字符字符串 / 16 字节 buffer / 名字含 encrypt|decrypt|bundle|key 的字段。
"""
import sys

import UnityPy

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"
P = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\globalgamemanagers"


def walk(d, prefix="", out=None, depth=0):
    if out is None:
        out = []
    if depth > 3 or not isinstance(d, dict):
        return out
    for k, v in d.items():
        name = "%s.%s" % (prefix, k) if prefix else k
        kl = k.lower()
        if any(t in kl for t in ("encrypt", "decrypt", "bundle", "key", "cn")):
            out.append((name, v))
        if isinstance(v, dict):
            walk(v, name, out, depth + 1)
    return out


env = UnityPy.load(P)
print("objects:", len(env.objects))
for obj in env.objects:
    tn = obj.type.name
    if tn not in ("PlayerSettings",):
        continue
    print("== %s pid=%d ==" % (tn, obj.path_id), flush=True)
    try:
        d = obj.read_typetree()
    except Exception as e:
        print("  read_typetree ERR", repr(e))
        continue
    print("  keys:", list(d.keys())[:40], flush=True)
    hits = walk(d)
    for n, v in hits:
        print("  HIT %s = %r" % (n, v), flush=True)
    # 所有 16 长度字符串
    for k, v in d.items():
        if isinstance(v, str) and len(v) == 16:
            print("  len16 %s = %r" % (k, v), flush=True)
