# -*- coding: utf-8 -*-
"""启动崩溃诊断：Player.log 时间线 + 关键行 + 崩溃转储 + ACE/dwmapi 现状。

为什么：本轮两次启动都在 `FsmUpdatePackageManifest` 附近退出，需区分「启动链本身不稳」
与「被 ACE / 崩溃处理器终止」。
判据：Player.log 的 mtime 是否随进程存活推进；尾部是否出现 ACE 错误码或 Unity 崩溃头。
"""
import hashlib
import os
import time

LOG = r"C:\Users\e-hen\AppData\LocalLow\YostarJP\AzurPromiliaJP\Player.log"
PREV = r"C:\Users\e-hen\AppData\LocalLow\YostarJP\AzurPromiliaJP\Player-prev.log"
GAME = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP"
KEYS = ("ACE", "AntiCheat", "crash", "Crash", "CRASH", "error", "Error", "Exception",
        "quit", "Quit", "Destroy", "OutOfMemory", "abort", "fatal", "Fatal")


def sha(p):
    if not os.path.exists(p):
        return "missing"
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def stat_line(p):
    if not os.path.exists(p):
        return "%s missing" % p
    st = os.stat(p)
    return "%s size=%d mtime=%s" % (p, st.st_size,
                                    time.strftime("%H:%M:%S", time.localtime(st.st_mtime)))


def main() -> int:
    now = time.strftime("%H:%M:%S")
    print("== NOW %s ==" % now)
    print(stat_line(LOG))
    print(stat_line(PREV))
    for name in ("ACE-Base64.dll", "ACE-Base64.orig.dll", "dwmapi.dll", "d3d9.dll"):
        p = os.path.join(GAME, name)
        if os.path.exists(p):
            st = os.stat(p)
            print("  %-22s size=%-11d mtime=%s sha=%s" % (name, st.st_size,
                                                          time.strftime("%m-%d %H:%M:%S", time.localtime(st.st_mtime)), sha(p)))
        else:
            print("  %-22s missing" % name)

    if os.path.exists(LOG):
        with open(LOG, "r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
        print("== LOG lines=%d ==" % len(lines))
        print("-- head 12 --")
        for ln in lines[:12]:
            print("H|" + ln.rstrip()[:220])
        print("-- tail 30 --")
        for ln in lines[-30:]:
            print("T|" + ln.rstrip()[:220])
        hits = [(i + 1, ln.rstrip()[:220]) for i, ln in enumerate(lines)
                if any(k in ln for k in KEYS)]
        print("== KEY HITS %d (last 25) ==" % len(hits))
        for n, ln in hits[-25:]:
            print("%d|%s" % (n, ln))

    for pat in ("crash", "*.dmp", "output_log", "Player.log.bak"):
        print("glob %s -> %s" % (pat, "skip"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
