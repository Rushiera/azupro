# -*- coding: utf-8 -*-
"""进程 + 日志文件现状（穿透管道限制）：python ps_diag.py

判据：tasklist 命中数 = 真实游戏进程数；Player*.log 的 size/mtime 指出哪个实例在写。
"""
import os
import subprocess
import sys
import time

DIRS = [
    r"C:\Users\e-hen\AppData\LocalLow\YostarJP\AzurPromiliaJP",
]


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass
    print("== NOW %s ==" % time.strftime("%H:%M:%S"))
    for img in ("AzurPromiliaJP.exe", "UnityCrashHandler64.exe", "AzurPromilia.exe"):
        r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq %s" % img],
                           capture_output=True, text=True, encoding="mbcs", errors="replace")
        body = [ln for ln in (r.stdout or "").splitlines() if img.lower() in ln.lower()]
        print("-- %s hits=%d" % (img, len(body)))
        for ln in body:
            print("   " + ln.strip()[:160])
    for d in DIRS:
        if not os.path.isdir(d):
            print("dir missing %s" % d)
            continue
        print("-- dir %s" % d)
        for name in sorted(os.listdir(d)):
            p = os.path.join(d, name)
            try:
                if os.path.isdir(p):
                    print("   [D] %-34s %s" % (name, time.strftime("%m-%d %H:%M:%S", time.localtime(os.stat(p).st_mtime))))
                else:
                    st = os.stat(p)
                    print("   [F] %-34s %10d %s" % (name, st.st_size, time.strftime("%m-%d %H:%M:%S", time.localtime(st.st_mtime))))
            except OSError as e:
                print("   ? %s %r" % (name, e))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
