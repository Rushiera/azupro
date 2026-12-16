# -*- coding: utf-8 -*-
"""hold_key（一次性提权动作）：把游戏提到前台 → 按下 VK → 保持 ms → 抬起。

为什么必须提权：游戏进程 HIGH（本轮实测 RID 0x3000），medium 进程的 SendInput 返回 0（UIPI 丢弃），
而 helper 只有「瞬时 down+up」的 tap —— 对 hold-to-move 的 ARPG 等于没有输入。

用法（提权拉起，会弹一次 UAC）：
  py-run workspace:azupro/raw/azupro/run/elevate_run.py <python.exe 绝对路径> D:\\Mau\\WorkSpace\\azupro\\raw\\azupro\\run\\hold_key.py 87 3000

产物：run/hold_result.json（ok / foreground / down / up / ms / ts）；判据 = ok=true 且 foreground=true。
"""
import ctypes
import json
import os
import sys
import time
from ctypes import wintypes as wt

RUN = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(RUN, "hold_result.json")
TITLE = "AzurPromiliaJP"
ULONG_PTR = ctypes.c_ulonglong if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_ulong
user32 = ctypes.windll.user32
k32 = ctypes.windll.kernel32


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD),
                ("time", wt.DWORD), ("dwExtraInfo", ULONG_PTR)]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wt.LONG), ("dy", wt.LONG), ("mouseData", wt.DWORD),
                ("dwFlags", wt.DWORD), ("time", wt.DWORD), ("dwExtraInfo", ULONG_PTR)]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wt.DWORD), ("wParamL", wt.WORD), ("wParamH", wt.WORD)]


class INPUT(ctypes.Structure):
    class _I(ctypes.Union):
        _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT), ("hi", HARDWAREINPUT)]

    _anonymous_ = ("i",)
    _fields_ = [("type", wt.DWORD), ("i", _I)]


user32.SendInput.argtypes = [wt.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
user32.SendInput.restype = wt.UINT

vk = int(sys.argv[1]) if len(sys.argv) > 1 else 87
ms = int(sys.argv[2]) if len(sys.argv) > 2 else 3000

res = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "vk": vk, "ms": ms}

adv = ctypes.windll.advapi32
adv.GetSidSubAuthorityCount.argtypes = [ctypes.c_void_p]
adv.GetSidSubAuthorityCount.restype = ctypes.POINTER(ctypes.c_ubyte)
adv.GetSidSubAuthority.argtypes = [ctypes.c_void_p, wt.DWORD]
adv.GetSidSubAuthority.restype = ctypes.POINTER(ctypes.c_ulong)


def self_integrity():
    """自证本进程完整性：medium 下的 SendInput 会被 UIPI 丢弃（回执仍=1，那是假绿）。"""
    TokenIntegrityLevel = 25
    h = k32.OpenProcess(0x1000, False, k32.GetCurrentProcessId())
    tok = wt.HANDLE()
    if not adv.OpenProcessToken(h, 0x0008, ctypes.byref(tok)):
        return None
    try:
        size = wt.DWORD(0)
        adv.GetTokenInformation(tok, TokenIntegrityLevel, None, 0, ctypes.byref(size))
        buf = (ctypes.c_byte * size.value)()
        adv.GetTokenInformation(tok, TokenIntegrityLevel, buf, size, ctypes.byref(size))
        sid = ctypes.cast(buf, ctypes.POINTER(ctypes.c_void_p))[0]
        n = adv.GetSidSubAuthorityCount(ctypes.c_void_p(sid))[0]
        return adv.GetSidSubAuthority(ctypes.c_void_p(sid), n - 1)[0]
    finally:
        k32.CloseHandle(tok)
        k32.CloseHandle(h)


try:
    rid = self_integrity()
    res["self_rid"] = rid
    res["self_level"] = ("system" if rid >= 0x4000 else "high" if rid >= 0x3000
                         else "medium" if rid >= 0x2000 else "low" if rid >= 0x1000 else "?")
except Exception as e:
    res["self_integrity_error"] = repr(e)[:120]
try:
    hwnd = user32.FindWindowW(None, TITLE)
    res["hwnd"] = hwnd
    if not hwnd:
        res["ok"] = False
        res["error"] = "window not found"
    else:
        user32.keybd_event(0x12, 0, 0, 0)
        fg0 = user32.GetForegroundWindow()
        tid = user32.GetWindowThreadProcessId(fg0, None)
        my = k32.GetCurrentThreadId()
        att = bool(user32.AttachThreadInput(tid, my, True))
        user32.ShowWindow(hwnd, 9)
        user32.SetForegroundWindow(hwnd)
        user32.BringWindowToTop(hwnd)
        user32.SetFocus(hwnd)
        if att:
            user32.AttachThreadInput(tid, my, False)
        user32.keybd_event(0x12, 0, 0x0002, 0)
        time.sleep(0.3)
        res["attached"] = att
        res["foreground"] = user32.GetForegroundWindow() == hwnd
        res["getfocus"] = user32.GetFocus()
        # 系统级判定：前台窗口所在线程的 hwndFocus / hwndActive（GetFocus 只看本线程队列，跨线程必回 0）
        fg = user32.GetForegroundWindow()
        gpid = wt.DWORD(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(gpid))
        res["game_pid"] = gpid.value
        fgpid = wt.DWORD(0)
        fgtid = user32.GetWindowThreadProcessId(fg, ctypes.byref(fgpid))

        class GUITHREADINFO(ctypes.Structure):
            _fields_ = [("cbSize", wt.DWORD), ("flags", wt.DWORD),
                        ("hwndActive", wt.HWND), ("hwndFocus", wt.HWND),
                        ("hwndCapture", wt.HWND), ("hwndMenuOwner", wt.HWND),
                        ("hwndMoveSize", wt.HWND), ("hwndCaret", wt.HWND),
                        ("rcCaret", wt.RECT)]

        gti = GUITHREADINFO()
        gti.cbSize = ctypes.sizeof(GUITHREADINFO)
        ok = user32.GetGUIThreadInfo(fgtid, ctypes.byref(gti))
        res["gti_ok"] = bool(ok)
        res["fg_hwnd"] = fg
        res["fg_pid"] = fgpid.value
        if ok:
            res["hwnd_active"] = gti.hwndActive
            res["hwnd_focus"] = gti.hwndFocus
            pidf = wt.DWORD(0)
            user32.GetWindowThreadProcessId(gti.hwndFocus, ctypes.byref(pidf))
            res["hwnd_focus_pid"] = pidf.value
            res["focus_in_game_proc"] = (pidf.value == gpid.value)
            res["focus_is_game_hwnd"] = (gti.hwndFocus == hwnd)
        res["input_struct_size"] = ctypes.sizeof(INPUT)
        arr = (INPUT * 1)()
        arr[0].type = 1
        arr[0].i.ki.wVk = vk
        arr[0].i.ki.dwFlags = 0
        ctypes.set_last_error(0)
        d = user32.SendInput(1, arr, ctypes.sizeof(INPUT))
        res["down"] = d
        res["err_down"] = ctypes.get_last_error()
        time.sleep(ms / 1000.0)
        arr2 = (INPUT * 1)()
        arr2[0].type = 1
        arr2[0].i.ki.wVk = vk
        arr2[0].i.ki.dwFlags = 0x0002
        ctypes.set_last_error(0)
        u = user32.SendInput(1, arr2, ctypes.sizeof(INPUT))
        res["up"] = u
        res["err_up"] = ctypes.get_last_error()
        res["ok"] = bool(d == 1 and u == 1 and res["foreground"])
except Exception as e:
    res["ok"] = False
    res["error"] = repr(e)[:200]

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(res, f, ensure_ascii=False, indent=1)
print(json.dumps(res, ensure_ascii=False))
