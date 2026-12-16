# -*- coding: utf-8 -*-
"""probe_dialog —— 枚举顶层窗口（重点 `#32770` 对话框），取全文本，可自动点「确定」。

为什么要它：`无法定位序数 N 于 XXX.dll` 这类模态框会**阻塞启动**且不进 MJLog/Player.log，
只能从窗口里读。没有它，这个毛病只能靠人肉复述（「报了个什么序数」）。

用法：
  py-run workspace:azupro/raw/azupro/run/probe_dialog.py                 # 列一次（只看可见且有标题的）
  py-run workspace:azupro/raw/azupro/run/probe_dialog.py --watch 120     # 每 1 s 扫一次，出现新对话框即打印
  py-run workspace:azupro/raw/azupro/run/probe_dialog.py --watch 120 --close   # 顺手点「确定」（IDOK），不点取消
  py-run workspace:azupro/raw/azupro/run/probe_dialog.py --all           # 连无标题窗口一起列

判据：出现 `DLG|#32770|<title>|<text>` = 有对话框；`--watch` 结束回 `WATCH|seen=<n>|closed=<n>`。
"""
import ctypes
import sys
import time
from ctypes import wintypes as wt

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

user32 = ctypes.WinDLL("user32", use_last_error=True)
EnumWindowsProc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)


def text_of(hwnd, n=1024):
    buf = ctypes.create_unicode_buffer(n)
    user32.GetWindowTextW(hwnd, buf, n)
    return buf.value


def class_of(hwnd):
    buf = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, buf, 256)
    return buf.value


def child_texts(hwnd):
    out = []

    def cb(h, _):
        cls = class_of(h)
        txt = text_of(h, 2048)
        if txt:
            out.append("%s:%s" % (cls, txt))
        return True

    user32.EnumChildWindows(hwnd, EnumWindowsProc(cb), 0)
    return out


def visible(hwnd):
    return bool(user32.IsWindowVisible(hwnd))


def scan(want_all=False):
    rows = []

    def cb(h, _):
        if want_all or visible(h):
            title = text_of(h)
            cls = class_of(h)
            if want_all or title or cls == "#32770":
                rows.append((h, cls, title, child_texts(h) if cls == "#32770" else []))
        return True

    user32.EnumWindows(EnumWindowsProc(cb), 0)
    return rows


def close_dlg(hwnd):
    """点「确定」：先按 IDOK=1 发 WM_COMMAND，再退化为直接 WM_CLOSE。"""
    WM_COMMAND = 0x0111
    WM_CLOSE = 0x0010
    user32.PostMessageW(hwnd, WM_COMMAND, 1, 0)
    time.sleep(0.2)
    if user32.IsWindow(hwnd):
        user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
        return "WM_CLOSE"
    return "IDOK"


def main(argv):
    want_all = "--all" in argv
    watch = int(argv[argv.index("--watch") + 1]) if "--watch" in argv else 0
    do_close = "--close" in argv
    seen, closed, known = 0, 0, set()
    if not watch:
        for h, cls, title, kids in scan(want_all):
            print("WIN|%d|%s|%s" % (h, cls, title))
            for k in kids:
                print("  TXT|%s" % k)
        return 0
    deadline = time.time() + watch
    while time.time() < deadline:
        for h, cls, title, kids in scan(want_all):
            if cls != "#32770":
                continue
            key = (h, title)
            if key in known:
                continue
            known.add(key)
            seen += 1
            print("DLG|%s|%s|%s" % (cls, title, " || ".join(kids)))
            if do_close:
                print("CLOSE|%d|%s" % (h, close_dlg(h)))
                closed += 1
        sys.stdout.flush()
        time.sleep(1.0)
    print("WATCH|seen=%d|closed=%d" % (seen, closed))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
