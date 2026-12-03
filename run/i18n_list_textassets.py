# -*- coding: utf-8 -*-
"""只读：列出 resources.assets 里全部 TextAsset（name + 长度 + 前 240 字符）。
用途：找语言相关配置（YoSDK_InitInfo / appConfig / builtInLangString 等）。"""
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
items = []
for obj in env.objects:
    if obj.type.name != "TextAsset":
        continue
    d = obj.read()
    s = d.m_Script
    items.append((obj.path_id, d.m_Name, len(s), s[:240]))
print("textassets=%d" % len(items))
for pid, name, ln, head in items:
    print("--- path_id=%d name=%r chars=%d" % (pid, name, ln))
    print("    %r" % head)
