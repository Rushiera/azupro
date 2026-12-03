# -*- coding: utf-8 -*-
"""删除本次实验写入的 QuickStart PlayerPrefs 键（恢复原状）。"""
import winreg

PATH = r"Software\YostarJP\AzurPromiliaJP"
NAMES = [
    "Azur.QuickStart.BypassLogin.Once_h4006807324",
    "Azur.QuickStart.DirectSmallScene.Once_h3894889497",
    "Azur.QuickStart.Diagnostics.Enabled_h3462283363",
    "Azur.QuickStart.Startup.PlayClickUtcTicks_h1345668825",
]

with winreg.OpenKey(winreg.HKEY_CURRENT_USER, PATH, 0, winreg.KEY_SET_VALUE) as k:
    for n in NAMES:
        try:
            winreg.DeleteValue(k, n)
            print("deleted", n)
        except FileNotFoundError:
            print("absent", n)
