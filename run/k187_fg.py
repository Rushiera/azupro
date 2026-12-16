# -*- coding: utf-8 -*-
"""k187_fg：读当前前台窗口（hwnd / 标题 / pid / 进程名）与游戏窗口句柄对比。

用途：注入准入第一律（G-观测面 §10.3）——SendInput 之前必须知道前台是不是游戏；
以及解释「输入 map 变成 BlanketInput」是否因为窗口失焦（OnApplicationFocus）。

用法：py-run workspace:azupro/raw/azupro/run/k187_fg.py [game标题，默认 AzurPromiliaJP]
"""
import ctypes
import json
import os
import subprocess
import sys
import time
from ctypes import wintypes as wt

TITLE = sys.argv[1] if len(sys.argv) > 1 else "AzurPromiliaJP"
u = ctypes.windll.user32
k32 = ctypes.windll.kernel32


def win_text(h):
    n = u.GetWindowTextLengthW(h)
    buf = ctypes.create_unicode_buffer(max(n + 1, 2))
    u.GetWindowTextW(h, buf, len(buf))
    return buf.value


def win_pid(h):
    pid = wt.DWORD(0)
    u.GetWindowThreadProcessId(h, ctypes.byref(pid))
    return pid.value


def proc_name(pid):
    try:
        out = subprocess.run(["tasklist", "/FI", "PID eq %d" % pid, "/FO", "CSV", "/NH"],
                             capture_output=True, timeout=10)
        s = out.stdout.decode("gbk", "replace").strip().splitlines()
        return s[0] if s else "?"
    except Exception as e:
        return "ERR:%s" % e


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    fg = u.GetForegroundWindow()
    game = u.FindWindowW(None, TITLE)
    rec = {
        "t": time.strftime("%Y-%m-%d %H:%M:%S"),
        "title_query": TITLE,
        "foreground": {"hwnd": fg, "text": win_text(fg), "pid": win_pid(fg),
                       "proc": proc_name(win_pid(fg)) if fg else None},
        "game": {"hwnd": game, "text": win_text(game) if game else None,
                 "pid": win_pid(game) if game else None},
        "is_game_foreground": bool(game) and fg == game,
        "fg_visible": bool(u.IsWindowVisible(fg)) if fg else None,
        "game_visible": bool(u.IsWindowVisible(game)) if game else None,
        "game_minimized": bool(u.IsIconic(game)) if game else None,
    }
    print(json.dumps(rec, ensure_ascii=False, indent=1))
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "k187_fg.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False, indent=1)
    print("out=%s" % out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
