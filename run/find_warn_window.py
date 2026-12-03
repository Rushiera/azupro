# -*- coding: utf-8 -*-
"""枚举顶层窗口标题（找 ACE「警告」弹窗 / 游戏主窗口），输出 JSON。

用法：py-run find_warn_window.py
判据：出现标题含「警告」/「ordinal」的窗口 = ACE 仍在拦。
"""
import ctypes
import ctypes.wintypes as wt
import json
import sys

user32 = ctypes.WinDLL("user32", use_last_error=True)
EnumWindowsProc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

rows = []


def cb(hwnd, lparam):
    n = user32.GetWindowTextLengthW(hwnd)
    if n <= 0:
        return True
    buf = ctypes.create_unicode_buffer(n + 2)
    user32.GetWindowTextW(hwnd, buf, n + 2)
    title = buf.value
    pid = wt.DWORD(0)
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    cls = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, cls, 256)
    rows.append({"hwnd": hex(hwnd), "pid": pid.value, "cls": cls.value, "title": title})
    return True


user32.EnumWindows(EnumWindowsProc(cb), 0)
hits = [r for r in rows if any(k in r["title"] for k in ("警告", "ordinal", "Azur", "碧蓝", "Blue"))]
print(json.dumps({"ok": True, "total": len(rows), "hits": hits[:40]}, ensure_ascii=False, indent=1))
