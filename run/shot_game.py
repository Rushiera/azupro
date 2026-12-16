# -*- coding: utf-8 -*-
"""置前游戏窗口 + 立即截图（同进程内完成，避免焦点被抢）。

用法：py-run workspace:azupro/raw/azupro/run/shot_game.py <输出png> [标题子串=AzurPromiliaJP] [等待秒=1.0]
输出：OK <path> <w>x<h> | target=<hwnd:title> | fg=<前台窗口标题>
判据：fg 含目标标题 → 截图即游戏画面；否则被别的窗口抢了焦点。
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

out = sys.argv[1] if len(sys.argv) > 1 else r"D:\Mau\WorkSpace\azupro\raw\azupro\run\shot_game.png"
needle = sys.argv[2] if len(sys.argv) > 2 else "AzurPromiliaJP"
wait_s = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0

user32 = ctypes.windll.user32
EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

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
user32.ShowWindow(hwnd, 9)          # SW_RESTORE
user32.SetForegroundWindow(hwnd)
user32.BringWindowToTop(hwnd)
time.sleep(wait_s)

fg = user32.GetForegroundWindow()
n = user32.GetWindowTextLengthW(fg)
buf = ctypes.create_unicode_buffer(n + 1)
user32.GetWindowTextW(fg, buf, n + 1)

img = ImageGrab.grab(all_screens=True)
img.save(out)
print("OK %s %dx%d | target=%x:%r | fg=%x:%r" % (out, img.size[0], img.size[1], hwnd, title, fg, buf.value))
