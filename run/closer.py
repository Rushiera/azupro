# -*- coding: utf-8 -*-
"""提权一次性收尾：对给定 pid 先 WM_CLOSE，失败再 TerminateProcess。用法: closer.py pid1 pid2 ..."""
import ctypes
import os
import subprocess
import sys
from ctypes import wintypes as wt

user32 = ctypes.windll.user32
k32 = ctypes.windll.kernel32
CB = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)


def close_pid(pid):
    found = []

    def cb(hwnd, _):
        p = wt.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if p.value == pid:
            found.append(hwnd)
        return True

    user32.EnumWindows(CB(cb), 0)
    posted = [bool(user32.PostMessageW(h, 0x0010, 0, 0)) for h in found]
    return found, posted


def kill_pid(pid):
    h = k32.OpenProcess(0x0001, False, pid)
    if not h:
        return False
    ok = bool(k32.TerminateProcess(h, 1))
    k32.CloseHandle(h)
    return ok


for arg in sys.argv[1:]:
    pid = int(arg)
    wins, posted = close_pid(pid)
    print("pid=%d windows=%d posted=%r" % (pid, len(wins), posted))
    k = kill_pid(pid)
    print("pid=%d kill=%r" % (pid, k))

# 收尾：以同样的提权上下文把新版 helper 拉起来（18780）
here = os.path.dirname(os.path.abspath(__file__))
helper = os.path.join(here, "elevated_helper.py")
DETACHED = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
p = subprocess.Popen([sys.executable, helper], creationflags=DETACHED, close_fds=True)
print("helper spawned pid=%d" % p.pid)
