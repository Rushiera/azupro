# -*- coding: utf-8 -*-
"""按进程名发 WM_CLOSE（干净关游戏，避免被 ACE 拦杀进程）。用法: py close_game.py [进程名]"""
import ctypes
import sys
from ctypes import wintypes

name = sys.argv[1] if len(sys.argv) > 1 else "AzurPromiliaJP.exe"

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
EnumWindows = user32.EnumWindows
EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
GetWindowThreadProcessId = user32.GetWindowThreadProcessId
PostMessageW = user32.PostMessageW
IsWindowVisible = user32.IsWindowVisible

WM_CLOSE = 0x0010
targets = []


def cb(hwnd, _):
    pid = wintypes.DWORD()
    GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    try:
        h = kernel32.OpenProcess(0x1000, False, pid.value)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return True
        buf = ctypes.create_unicode_buffer(1024)
        size = wintypes.DWORD(1024)
        kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size))
        kernel32.CloseHandle(h)
    except Exception:
        return True
    if buf.value.lower().endswith(name.lower()) and IsWindowVisible(hwnd):
        targets.append((hwnd, pid.value, buf.value))
    return True


EnumWindows(EnumWindowsProc(cb), 0)
if not targets:
    print("no visible window for %s" % name)
else:
    for hwnd, pid, path in targets:
        ok = PostMessageW(hwnd, WM_CLOSE, 0, 0)
        print("WM_CLOSE hwnd=%s pid=%d ok=%s path=%s" % (hwnd, pid, ok, path))
