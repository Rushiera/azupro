# -*- coding: utf-8 -*-
"""只读：枚举当前可见顶层窗口（hwnd / 标题 / pid），用于找游戏窗口。"""
import ctypes
import sys
from ctypes import wintypes

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

user32 = ctypes.windll.user32
EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

rows = []


def cb(hwnd, _lparam):
    if not user32.IsWindowVisible(hwnd):
        return True
    n = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(n + 1) if n else None
    title = ""
    if buf is not None:
        user32.GetWindowTextW(hwnd, buf, n + 1)
        title = buf.value
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    rect = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    rows.append((hwnd, title, pid.value, rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top))
    return True


user32.EnumWindows(EnumProc(cb), 0)
print("visible_toplevel=%d" % len(rows))
for hwnd, title, pid, x, y, w, h in rows:
    if title.strip():
        print("%08x pid=%-6d %4dx%-4d @(%d,%d) %r" % (hwnd, pid, w, h, x, y, title[:80]))
print("--- all (incl untitled) ---")
for hwnd, title, pid, x, y, w, h in rows:
    if not title.strip():
        print("%08x pid=%-6d %4dx%-4d @(%d,%d) %r" % (hwnd, pid, w, h, x, y, title))
