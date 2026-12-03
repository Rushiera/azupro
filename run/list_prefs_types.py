# -*- coding: utf-8 -*-
"""只读：列出 HKCU YoSDK PlayerPrefs 的名称、类型、长度。"""
import winreg

PATH = r"Software\YostarJP\AzurPromiliaJP"
with winreg.OpenKey(winreg.HKEY_CURRENT_USER, PATH) as k:
    i = 0
    while True:
        try:
            name, val, typ = winreg.EnumValue(k, i)
        except OSError:
            break
        i += 1
        n = len(val) if isinstance(val, (bytes, str)) else 4
        print("%-52s type=%-2d len=%d" % (name, typ, n))
