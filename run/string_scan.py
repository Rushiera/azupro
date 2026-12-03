# -*- coding: utf-8 -*-
"""只读字符串扫描：找提权 / 启动链相关 API 与关键词。"""
import sys

PATS = [
    "runas",
    "ShellExecute",
    "elevat",
    "UAC",
    "requireAdministrator",
    "asInvoker",
    "SeDebugPrivilege",
    "CreateProcessWithTokenW",
    "CreateProcessAsUser",
    "fodhelper",
    "computerdefaults",
    "sdclt",
    "ACE-Base64",
    "ACE-Service64",
    "AntiCheatExpert",
    "SGuard",
]


def scan(path):
    try:
        with open(path, "rb") as f:
            data = f.read()
    except Exception as e:
        print("== %s ERR %s" % (path, e))
        return
    print("== %s (%d bytes)" % (path, len(data)))
    for pat in PATS:
        for enc, label in ((pat.encode("ascii", "ignore"), "a"), (pat.encode("utf-16le"), "w")):
            hits = []
            start = 0
            while True:
                i = data.find(enc, start)
                if i < 0:
                    break
                hits.append(i)
                start = i + 1
                if len(hits) >= 5:
                    break
            if hits:
                print("   %-28s %s hits=%d %s" % (pat, label, len(hits), hits))
    print()


if __name__ == "__main__":
    for p in sys.argv[1:]:
        scan(p)
