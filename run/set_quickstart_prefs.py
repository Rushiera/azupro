# -*- coding: utf-8 -*-
"""写 HKCU YoSDK PlayerPrefs：QuickStart 键（默认 dry-run；--apply 落盘，先备份原值）。"""
import json
import sys
import time
import winreg

PATH = r"Software\YostarJP\AzurPromiliaJP"
BACKUP = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\quickstart_prefs_backup.json"

KEYS = [
    ("Azur.QuickStart.BypassLogin.Once_h4006807324", winreg.REG_DWORD, 1),
    ("Azur.QuickStart.DirectSmallScene.Once_h3894889497", winreg.REG_DWORD, 1),
    ("Azur.QuickStart.Diagnostics.Enabled_h3462283363", winreg.REG_DWORD, 1),
]

TICKS_KEY = "Azur.QuickStart.Startup.PlayClickUtcTicks_h1345668825"


def read(key, name):
    try:
        val, typ = winreg.QueryValueEx(key, name)
        return {"value": val if not isinstance(val, bytes) else val.hex(), "type": typ}
    except FileNotFoundError:
        return None


def main():
    apply = "--apply" in sys.argv
    ticks = int((time.time() + 62135596800) * 10_000_000)
    plan = list(KEYS) + [(TICKS_KEY, winreg.REG_BINARY, (str(ticks) + "\0").encode("utf-8"))]
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, PATH, 0, winreg.KEY_READ | winreg.KEY_SET_VALUE) as k:
        before = {name: read(k, name) for name, _, _ in plan}
        print("== existing ==")
        for name, val in before.items():
            print("%s = %r" % (name, val))
        print("== plan ==")
        for name, typ, val in plan:
            print("%s (%s) = %r" % (name, {1: "SZ", 3: "BIN", 4: "DWORD"}.get(typ, typ), val))
        print("ticks =", ticks)
        if not apply:
            print("dry-run（未写入）；加 --apply 落盘")
            return
        with open(BACKUP, "w", encoding="utf-8") as f:
            json.dump(before, f, ensure_ascii=False, indent=1)
        for name, typ, val in plan:
            winreg.SetValueEx(k, name, 0, typ, val)
        print("== after ==")
        for name, _, _ in plan:
            print("%s = %r" % (name, read(k, name)))
        print("backup =", BACKUP)


if __name__ == "__main__":
    main()
