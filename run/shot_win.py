# -*- coding: utf-8 -*-
"""置前游戏窗口并截图（ctypes + PIL）。

用法：py-run workspace:azupro/raw/azupro/run/shot_win.py <延迟秒> <输出png> [标题子串]
输出：OK <path> <w>x<h> | wins=<hwnd:title 或 NONE>
判据：窗口标题含子串且被置前 → 截图为游戏画面；否则 wins=NONE 说明窗口没找到。
"""
import ctypes
import sys
import time
from ctypes import wintypes

from PIL import ImageGrab

delay = float(sys.argv[1]) if len(sys.argv) > 1 else 30.0
out = sys.argv[2] if len(sys.argv) > 2 else r"D:\Mau\WorkSpace\azupro\raw\azupro\run\shot_win.png"
needle = sys.argv[3] if len(sys.argv) > 3 else "Azur"

user32 = ctypes.windll.user32
EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

time.sleep(delay)

found = []


def cb(hwnd, _lparam):
    if not user32.IsWindowVisible(hwnd):
        return True
    n = user32.GetWindowTextLengthW(hwnd)
    if n == 0:
        return True
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(hwnd, buf, n + 1)
    if needle.lower() in buf.value.lower():
        found.append((hwnd, buf.value))
    return True


user32.EnumWindows(EnumProc(cb), 0)
info = []
if found:
    hwnd, title = found[0]
    user32.ShowWindow(hwnd, 9)  # SW_RESTORE
    user32.SetForegroundWindow(hwnd)
    user32.BringWindowToTop(hwnd)
    info.append("%x:%s" % (hwnd, title))
    time.sleep(1.5)

img = ImageGrab.grab(all_screens=True)
img.save(out)
print("OK", out, "%dx%d" % img.size, "| wins=", ";".join(info) if info else "NONE")
