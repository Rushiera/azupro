# -*- coding: utf-8 -*-
"""只读：计算 Azur QuickStart PlayerPrefs 键的 Unity _h 后缀（djb2_xor / UTF-8）。"""
KEYS = [
    "Azur.QuickStart.BypassLogin.Once",
    "Azur.QuickStart.DirectSmallScene.Once",
    "Azur.QuickStart.DirectSmallScene.ApplyOrigin.Once",
    "Azur.QuickStart.AutoStartJourney.Once",
    "Azur.QuickStart.Startup.PlayClickUtcTicks",
    "Azur.QuickStart.Diagnostics.Enabled",
    "Azur.QuickStart.UIPlatformOverride",
    "Azur.QuickStart.DirectSmallSceneId",
]


def djb2_xor(s):
    h = 5381
    for c in s.encode("utf-8"):
        h = ((h * 33) ^ c) & 0xFFFFFFFF
    return h


for k in KEYS:
    print("%s_h%d" % (k, djb2_xor(k)))
