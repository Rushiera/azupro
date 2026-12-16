# -*- coding: utf-8 -*-
"""读 HKCU YoSDK 持久化值（用户信息结构）"""
import winreg, json

PATH = r"Software\YostarJP\AzurPromiliaJP"
res = {}
with winreg.OpenKey(winreg.HKEY_CURRENT_USER, PATH) as k:
    i = 0
    while True:
        try:
            name, val, typ = winreg.EnumValue(k, i)
        except OSError:
            break
        i += 1
        if isinstance(val, bytes):
            try:
                s = val.rstrip(b"\x00").decode("utf-8", "replace")
            except Exception:
                s = val.hex()
        else:
            s = str(val)
        res[name] = s

for k, v in res.items():
    if k.startswith(("YoSDK", "RELEASE", "eventDataInfo")):
        print("=" * 10, k)
        print(v[:1200])
json.dump(res, open(r"D:\Mau\WorkSpace\azupro\raw\azupro\run\sdk_registry.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
