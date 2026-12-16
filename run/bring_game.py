# -*- coding: utf-8 -*-
"""bring_game：把游戏窗口临时提到最上层（绕前台锁），可选点击客户区，然后恢复非置顶。

用法：py-run workspace:azupro/raw/azupro/run/bring_game.py <x> <y> [holdSec=3] [topmostOnly=0]
判据：回执 topmost=true 且 foreground=<bool>；点击后客户端日志出现 LButton:OnClick。
为什么不用 SetForegroundWindow 单打：用户正在用别的窗口时前台锁生效（helper activate 返回
foreground:false），SetWindowPos(HWND_TOPMOST) 不需要前台权限，能真实盖在最上面收点击。
"""
import ctypes
import sys
import time
from ctypes import wintypes

user32 = ctypes.windll.user32
x = int(sys.argv[1]) if len(sys.argv) > 1 else 960
y = int(sys.argv[2]) if len(sys.argv) > 2 else 540
hold = float(sys.argv[3]) if len(sys.argv) > 3 else 3.0
topmost_only = (len(sys.argv) > 4 and sys.argv[4] == "1")

TITLE = "AzurPromiliaJP"
HWND_TOPMOST = -1
HWND_NOTOPMOST = -2
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_SHOWWINDOW = 0x0040
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004

hwnd = user32.FindWindowW(None, TITLE)
if not hwnd:
    print("ERR window not found")
    sys.exit(1)

user32.ShowWindow(hwnd, 9)  # SW_RESTORE
user32.SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOSIZE | SWP_NOMOVE | SWP_SHOWWINDOW)
topmost = bool(user32.GetWindowLongW(hwnd, -20) & 0x8)  # GWL_EXSTYLE & WS_EX_TOPMOST
fg = user32.GetForegroundWindow() == hwnd

if not topmost_only:
    # 前台锁绕行：先模拟一次 ALT 按下（解锁前台），再 SetForegroundWindow，最后 ALT 抬起
    user32.keybd_event(0x12, 0, 0, 0)  # VK_MENU down
    fg_hwnd = user32.GetForegroundWindow()
    fg_tid = user32.GetWindowThreadProcessId(fg_hwnd, None)
    my_tid = ctypes.windll.kernel32.GetCurrentThreadId()
    attached = bool(user32.AttachThreadInput(fg_tid, my_tid, True))
    user32.SetForegroundWindow(hwnd)
    user32.BringWindowToTop(hwnd)
    user32.SetFocus(hwnd)
    if attached:
        user32.AttachThreadInput(fg_tid, my_tid, False)
    user32.keybd_event(0x12, 0, 0x0002, 0)  # VK_MENU up
    time.sleep(0.2)
    fg = user32.GetForegroundWindow() == hwnd

    pt = wintypes.POINT(x, y)
    user32.ClientToScreen(hwnd, ctypes.byref(pt))
    user32.SetCursorPos(pt.x, pt.y)
    time.sleep(0.15)
    user32.mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
    user32.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
    print("click client=(%d,%d) screen=(%d,%d)" % (x, y, pt.x, pt.y))

time.sleep(hold)
user32.SetWindowPos(hwnd, HWND_NOTOPMOST, 0, 0, 0, 0, SWP_NOSIZE | SWP_NOMOVE)
print("OK topmost=%s foreground=%s hwnd=%d" % (topmost, fg, hwnd))
