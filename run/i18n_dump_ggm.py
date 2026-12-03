# -*- coding: utf-8 -*-
"""只读：读 globalgamemanagers，列对象类型 + BuildSettings/PlayerSettings 字段（找 UnityCN 的 assetBundleEncryptKey）。"""
import io
import pathlib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import UnityPy

P = pathlib.Path(r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\globalgamemanagers")
env = UnityPy.load(io.BytesIO(P.read_bytes()))
print("objects=%d" % len(env.objects))
for obj in env.objects:
    tn = obj.type.name
    try:
        d = obj.read()
    except Exception as exc:  # noqa: BLE001
        print("-- %s pid=%d read_err=%s" % (tn, obj.path_id, type(exc).__name__))
        continue
    attrs = {k: v for k, v in d.__dict__.items() if not k.startswith("_") and not callable(v)}
    keys = list(attrs.keys())
    print("-- %s pid=%d fields=%s" % (tn, obj.path_id, ",".join(keys[:24])))
    if tn in ("BuildSettings", "PlayerSettings"):
        for k in keys:
            v = attrs[k]
            s = repr(v)
            if len(s) > 200:
                s = s[:200] + "..."
            print("     %s = %s" % (k, s))
