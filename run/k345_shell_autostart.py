# -*- coding: utf-8 -*-
"""k345_shell_autostart.py — 等 LurukaPS 壳的启动对话框并自动点「启动游戏」。

背景：国服形态走 LurukaPS.exe（Unity 宿主，tools/shell）。它启动时弹一个模态对话框
（窗口标题 "LurukaPS" · class #32770）；点「启动游戏 / Start Game」(IDOK) 才会
save_config 并继续 LoadLibrary(UnityPlayer) → UnityMain。
本脚本轮询 EnumWindows 找这个窗口，PostMessage WM_COMMAND(IDOK) → 窗口关闭 → exit 0。

用法：
  py-run workspace:azupro/raw/azupro/run/k345_shell_autostart.py [--timeout 120] [--title LurukaPS]

判据（stdout 一行）：
  SHELL|dialog=1|clicked=1|hwnd=0x...|waited=1.2s
  SHELL|dialog=0|timeout=120.0s
exit 0 = 已点到且窗口关了；1 = 没等到窗口 / 窗口点不掉
"""
import ctypes
import sys
import time
from ctypes import wintypes

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

user32 = ctypes.WinDLL("user32", use_last_error=True)

WM_COMMAND = 0x0111
IDOK = 1


def list_windows(title):
    """枚举可见顶层窗口，返回 [(hwnd, class), ...] —— 标题完全等于 title 的。"""
    matches = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def _cb(hwnd, lparam):
        if not user32.IsWindowVisible(hwnd):
            return True
        n = user32.GetWindowTextLengthW(hwnd)
        if n <= 0:
            return True
        buf = ctypes.create_unicode_buffer(n + 1)
        user32.GetWindowTextW(hwnd, buf, n + 1)
        if buf.value == title:
            cls = ctypes.create_unicode_buffer(64)
            user32.GetClassNameW(hwnd, cls, 64)
            matches.append((int(hwnd), cls.value))
        return True

    user32.EnumWindows(_cb, 0)
    return matches


def main(argv):
    timeout = 120.0
    title = "LurukaPS"
    i = 1
    while i < len(argv):
        if argv[i] == "--timeout" and i + 1 < len(argv):
            try:
                timeout = float(argv[i + 1])
            except ValueError:
                timeout = 120.0
            i += 2
        elif argv[i] == "--title" and i + 1 < len(argv):
            title = argv[i + 1]
            i += 2
        else:
            i += 1

    t0 = time.time()
    tries = 0
    while time.time() - t0 < timeout:
        hits = list_windows(title)
        dialogs = [h for h, c in hits if c == "#32770"]
        if dialogs:
            hwnd = dialogs[0]
            tries += 1
            user32.PostMessageW(hwnd, WM_COMMAND, IDOK, 0)
            w = time.time()
            while time.time() - w < 6.0:
                time.sleep(0.2)
                if not user32.IsWindow(hwnd):
                    print("SHELL|dialog=1|clicked=1|hwnd=0x%X|waited=%.1fs|tries=%d"
                          % (hwnd, time.time() - t0, tries))
                    return 0
            # 窗口还在：可能校验弹了 MessageBox（open_id 不合法 / api_url 不合法）
            if tries >= 5:
                print("SHELL|dialog=1|clicked=0|still_open=0x%X|tries=%d"
                      % (hwnd, tries))
                return 1
            time.sleep(1.0)
        else:
            time.sleep(0.4)
    print("SHELL|dialog=0|timeout=%.1fs" % (time.time() - t0))
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
