# -*- coding: utf-8 -*-
"""只读：djb2_xor 逐对核对（含编码变体）。"""
PAIRS = [
    ("Screenmanager Resolution Width", 182942802),
    ("Screenmanager Resolution Height", 2627697771),
    ("local_package_version1.0.0.16", 2708080272),
    ("YoSDK_CommonInfo__", 404288620),
    ("YoSDK_UserInfo__", 251474384),
    ("YoSDK_InitInfo__", 2428683067),
    ("YoSDK_InitInfo_jp", 3430975841),
    ("Screenmanager Fullscreen mode", 3630240806),
    ("unity.player_session_count", 922449978),
    ("unity.player_sessionid", 1351336811),
    ("Screenmanager Stereo 3D", 1665754519),
    ("UnitySelectMonitor", 17969598),
    ("Screenmanager Window Position X", 4088080503),
    ("Screenmanager Window Position Y", 4088080502),
]


def djb2_xor(b):
    h = 5381
    for c in b:
        h = ((h * 33) ^ c) & 0xFFFFFFFF
    return h


for key, expect in PAIRS:
    variants = {
        "utf8": key.encode("utf-8"),
        "utf8z": key.encode("utf-8") + b"\0",
        "utf16le": key.encode("utf-16-le"),
        "utf16lez": key.encode("utf-16-le") + b"\0\0",
        "utf16be": key.encode("utf-16-be"),
    }
    hits = [n for n, v in variants.items() if djb2_xor(v) == expect]
    print("%-38s expect=%-10d %s" % (key, expect, hits or "-"))
