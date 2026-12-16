# -*- coding: utf-8 -*-
"""后台截图游戏窗口（PrintWindow，不抢前台、不改窗口状态）。

用法：py-run workspace:azupro/raw/azupro/run/shot_game_bg.py <输出png> [标题子串=AzurPromiliaJP]
输出：OK <path> <w>x<h> | hwnd=<hex:title> | minimized=0/1 | fg=<前台窗口> | printwindow_ok=0/1
判据：printwindow_ok=1 且像素非全黑 → 图可用；否则只作窗口状态读数。
"""
import ctypes
import os
import sys
from ctypes import wintypes

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

out = sys.argv[1] if len(sys.argv) > 1 else r"D:\Mau\WorkSpace\azupro\raw\azupro\run\shot_bg.png"
needle = sys.argv[2] if len(sys.argv) > 2 else "AzurPromiliaJP"

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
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
r = wintypes.RECT()
user32.GetWindowRect(hwnd, ctypes.byref(r))
w, h = r.right - r.left, r.bottom - r.top
minimized = 1 if user32.IsIconic(hwnd) else 0
visible = 1 if user32.IsWindowVisible(hwnd) else 0

fg = user32.GetForegroundWindow()
n = user32.GetWindowTextLengthW(fg)
buf = ctypes.create_unicode_buffer(n + 1)
user32.GetWindowTextW(fg, buf, n + 1)

# PrintWindow with PW_RENDERFULLCONTENT (2)
hdc = user32.GetWindowDC(hwnd)
mdc = gdi32.CreateCompatibleDC(hdc)
bmp = gdi32.CreateCompatibleBitmap(hdc, max(1, w), max(1, h))
gdi32.SelectObject(mdc, bmp)
ok = user32.PrintWindow(hwnd, mdc, 2)
print("hwnd=%x title=%r rect=%dx%d minimized=%d visible=%d printwindow_ok=%d fg=%r"
      % (hwnd, title, w, h, minimized, visible, ok, buf.value))

if not ok:
    print("OK %s | printwindow_failed" % out)
    sys.exit(2)

# BITMAPINFOHEADER 取像素
class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG),
                ("biHeight", wintypes.LONG), ("biPlanes", wintypes.WORD),
                ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
                ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD),
                ("biClrImportant", wintypes.DWORD)]

bi = BITMAPINFOHEADER()
bi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
bi.biWidth = w
bi.biHeight = -h  # top-down
bi.biPlanes = 1
bi.biBitCount = 32
bi.biCompression = 0
stride = w * 4
buf_len = stride * h
bits = ctypes.create_string_buffer(buf_len)
got = gdi32.GetDIBits(mdc, bmp, 0, h, bits, ctypes.byref(bi), 0)
print("GetDIBits=%d bytes=%d" % (got, buf_len))

# 统计非黑像素
nz = sum(1 for i in range(0, min(buf_len, 4 * 1024 * 1024), 4) if bits.raw[i] or bits.raw[i + 1] or bits.raw[i + 2])
print("nonzero_sample=%d" % nz)

try:
    from PIL import Image
    img = Image.frombuffer("RGBA", (w, h), bits.raw, "raw", "BGRA", stride, 1)
    img.convert("RGB").save(out)
    print("OK %s %dx%d" % (out, w, h))
except Exception as exc:  # noqa: BLE001
    print("SAVE_FAIL %s" % exc)

gdi32.DeleteObject(bmp)
gdi32.DeleteDC(mdc)
user32.ReleaseDC(hwnd, hdc)
