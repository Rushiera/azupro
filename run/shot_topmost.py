# -*- coding: utf-8 -*-
"""把游戏窗口临时置顶（HWND_TOPMOST）→ 截图 → 取消置顶。不依赖前台焦点。

用法：py-run workspace:azupro/raw/azupro/run/shot_topmost.py <输出png> [标题子串=AzurPromiliaJP] [等待秒=1.0]
输出：OK <path> | target=<hwnd:title> | fg=<前台窗口>
"""
import ctypes
import sys
import time
from ctypes import wintypes

from PIL import ImageGrab

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

out = sys.argv[1] if len(sys.argv) > 1 else r"D:\Mau\WorkSpace\azupro\raw\azupro\run\shot_topmost.png"
needle = sys.argv[2] if len(sys.argv) > 2 else "AzurPromiliaJP"
wait_s = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0

user32 = ctypes.windll.user32
EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
HWND_TOPMOST = -1
HWND_NOTOPMOST = -2
SWP_NOMOVE = 0x0002
SWP_NOSIZE = 0x0001
SWP_SHOWWINDOW = 0x0040

found = []


def cb(hwnd, _lparam):
    n = user32.GetWindowTextLengthW(hwnd)
    if n == 0:
        return True
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(hwnd, buf, n + 1)
    if needle.lower() in buf.value.lower():
        found.append((hwnd, buf.value))
    return True


user32.EnumWindows(EnumProc(cb), 0)
if not found:
    print("OK %s | target=NONE" % out)
    sys.exit(1)

hwnd, title = found[0]
user32.ShowWindow(hwnd, 9)
user32.SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW)
time.sleep(wait_s)

img = ImageGrab.grab(all_screens=True)
img.save(out)

fg = user32.GetForegroundWindow()
n = user32.GetWindowTextLengthW(fg)
buf = ctypes.create_unicode_buffer(n + 1)
user32.GetWindowTextW(fg, buf, n + 1)
user32.SetWindowPos(hwnd, HWND_NOTOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE)
print("OK %s %dx%d | target=%x:%r | fg=%x:%r" % (out, img.size[0], img.size[1], hwnd, title, fg, buf.value))
