# -*- coding: utf-8 -*-
"""只读：找 resources.assets 里 name=YooAssetSettings / AzurSettings 的对象并打印 raw data（找 bundle key / 前缀）。"""
import io
import pathlib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import UnityPy

P = pathlib.Path(r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\resources.assets")
env = UnityPy.load(io.BytesIO(P.read_bytes()))
want = ("YooAssetSettings", "AzurSettings", "GlobalSerializationConfig")
for obj in env.objects:
    try:
        d = obj.read()
    except Exception as exc:  # noqa: BLE001
        continue
    name = getattr(d, "m_Name", "")
    if name in want:
        raw = None
        try:
            raw = obj.get_raw_data()
        except Exception:  # noqa: BLE001
            try:
                raw = bytes(d.m_Script, "utf-8") if isinstance(getattr(d, "m_Script", None), str) else None
            except Exception:  # noqa: BLE001
                raw = None
        print("== %s (%s) path_id=%d" % (name, obj.type.name, obj.path_id))
        if raw is None:
            print("   raw=unavailable")
            continue
        print("   len=%d" % len(raw))
        print("   hex=", raw[:160].hex())
        try:
            print("   ascii=", repr(raw[:240].decode("utf-8", "replace")))
        except Exception:  # noqa: BLE001
            pass
