# -*- coding: utf-8 -*-
"""只读 ACE 分型探针：目录 / 驱动文件 / 服务注册表项。不写任何东西。"""
import os
import winreg


def list_dir(p, filt=None):
    print("== DIR %s" % p)
    try:
        names = sorted(os.listdir(p))
    except Exception as e:
        print("   ERR %s" % e)
        return
    shown = 0
    for n in names:
        if filt and not filt(n):
            continue
        fp = os.path.join(p, n)
        try:
            sz = os.path.getsize(fp)
        except OSError:
            sz = -1
        print("   %-44s %s" % (n, sz))
        shown += 1
    print("   total=%d shown=%d" % (len(names), shown))


def reg_services():
    base = r"SYSTEM\CurrentControlSet\Services"
    try:
        k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base)
    except Exception as e:
        print("== REG open ERR %s" % e)
        return
    hits = []
    i = 0
    while True:
        try:
            name = winreg.EnumKey(k, i)
        except OSError:
            break
        i += 1
        up = name.upper()
        if "ACE" in up or "ANTICHEAT" in up or "SGUARD" in up:
            hits.append(name)
    print("== REG services matched (%d): %s" % (len(hits), hits))
    for name in hits:
        try:
            sk = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base + "\\" + name)
            vals = {}
            j = 0
            while True:
                try:
                    vn, vv, vt = winreg.EnumValue(sk, j)
                except OSError:
                    break
                j += 1
                vals[vn] = vv
            keep = {}
            for kk in ("DisplayName", "ImagePath", "Start", "Type", "Description"):
                if kk in vals:
                    keep[kk] = vals[kk]
            print("   [%s] %s" % (name, keep))
        except Exception as e:
            print("   [%s] ERR %s" % (name, e))


def main():
    for p in (
        r"C:\Program Files\AntiCheatExpert",
        r"C:\Program Files (x86)\AntiCheatExpert",
        r"C:\ProgramData\AntiCheatExpert",
    ):
        list_dir(p)
    list_dir(r"C:\Windows\System32\drivers", lambda n: "ACE" in n.upper())
    list_dir(
        r"C:\Windows\System32\DriverStore\FileRepository",
        lambda n: "ace" in n.lower() or "anticheat" in n.lower(),
    )
    reg_services()


if __name__ == "__main__":
    main()
