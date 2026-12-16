# -*- coding: utf-8 -*-
"""写 HKCU YoSDK LaunchOptions 本地存档：加入 QuickStart 字段（默认 dry-run）。"""
import json
import sys
import winreg

PATH = r"Software\YostarJP\AzurPromiliaJP"
NAME = "RELEASE_LOCAL_SAVE_KEY_h2243440456"
BACKUP = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\launch_options_backup.json"
ADD = {"bypassLogin": True, "directSmallScene": True, "autoStartJourney": True}


def main():
    apply = "--apply" in sys.argv
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, PATH, 0, winreg.KEY_READ | winreg.KEY_SET_VALUE) as k:
        val, typ = winreg.QueryValueEx(k, NAME)
        raw = val.decode("utf-8") if isinstance(val, bytes) else val
        print("type=%d bytes=%d" % (typ, len(raw)))
        print("before:", raw[:1200])
        obj = json.loads(raw)
        for key, v in ADD.items():
            obj[key] = v
        new = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
        print("after :", new[:1400])
        if not apply:
            print("dry-run（未写入）；加 --apply 落盘")
            return
        with open(BACKUP, "w", encoding="utf-8") as f:
            json.dump({"name": NAME, "type": typ, "value": raw}, f, ensure_ascii=False, indent=1)
        winreg.SetValueEx(k, NAME, 0, typ, new)
        print("written; backup =", BACKUP)


if __name__ == "__main__":
    main()
