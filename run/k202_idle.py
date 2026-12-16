# -*- coding: utf-8 -*-
"""k202_idle：系统级「最后一次键鼠输入距今多久」+ 前台窗口（判线补充读数）。

用途：k187_fg 只给「前台是谁」，不给「她在不在敲键盘」。判线需要两个读数：
  ① 前台窗口（k187_fg）
  ② 系统最后一次输入距今秒数（本脚本，GetLastInputInfo）
判据（合起来用，单条都不够）：
  - 前台=游戏 → 一线（她在玩游戏）
  - 前台≠游戏 且 idle < 60 s → 她在用（不抢前台）
  - 前台≠游戏 且 idle ≥ 300 s → 判「不在用」（可起一轮；起游戏仍会抢前台，但她 5 min 未动键鼠）
  60–300 s 之间 = 灰区：再测一次，两次都 ≥120 s 且仍在涨才判「不在用」。

用法：py-run workspace:azupro/raw/azupro/run/k202_idle.py
输出：JSON（t / idleSeconds / foreground.text / foreground.pid / verdict）
"""
import ctypes
import json
import sys
import time
from ctypes import wintypes as wt


class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", wt.UINT), ("dwTime", wt.DWORD)]


def win_text(h):
    u = ctypes.windll.user32
    n = u.GetWindowTextLengthW(h)
    buf = ctypes.create_unicode_buffer(max(n + 1, 2))
    u.GetWindowTextW(h, buf, len(buf))
    return buf.value


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    u = ctypes.windll.user32
    k32 = ctypes.windll.kernel32

    lii = LASTINPUTINFO()
    lii.cbSize = ctypes.sizeof(LASTINPUTINFO)
    ok = u.GetLastInputInfo(ctypes.byref(lii))
    now = k32.GetTickCount()
    # GetTickCount 32 位回绕：用无符号差值
    idle_s = ((now - lii.dwTime) & 0xFFFFFFFF) / 1000.0 if ok else None

    fg = u.GetForegroundWindow()
    pid = wt.DWORD(0)
    u.GetWindowThreadProcessId(fg, ctypes.byref(pid))

    if idle_s is None:
        verdict = "UNKNOWN"
    elif idle_s < 60:
        verdict = "IN_USE"
    elif idle_s >= 300:
        verdict = "IDLE"
    else:
        verdict = "GREY"

    rec = {
        "t": time.strftime("%Y-%m-%d %H:%M:%S"),
        "ok": bool(ok),
        "idleSeconds": round(idle_s, 1) if idle_s is not None else None,
        "foreground": {"hwnd": fg, "text": win_text(fg) if fg else None, "pid": pid.value},
        "verdict": verdict,
    }
    print(json.dumps(rec, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
