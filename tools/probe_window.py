"""枚举当前所有顶层窗口（含不可见），按标题/类名过滤，用于探测「找不到序数」弹框与游戏窗口。

用法：python probe_window.py [keyword]
判据：命中行 = hwnd / pid / tid / class / title；无命中 = 只打印总数。
"""
import ctypes
import ctypes.wintypes as wt
import sys

user32 = ctypes.WinDLL("user32", use_last_error=True)
EnumWindows = user32.EnumWindows
EnumWindowsProc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

rows = []


def cb(hwnd, lparam):
    length = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(length + 2)
    user32.GetWindowTextW(hwnd, buf, length + 2)
    cls = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, cls, 256)
    pid = wt.DWORD(0)
    tid = user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    vis = user32.IsWindowVisible(hwnd)
    rows.append((hwnd, pid.value, tid, cls.value, buf.value, bool(vis)))
    return True


def main():
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:
        pass
    kw = sys.argv[1].lower() if len(sys.argv) > 1 else ""
    EnumWindows(EnumWindowsProc(cb), 0)
    print(f"total_windows={len(rows)}")
    for hwnd, pid, tid, cls, title, vis in rows:
        blob = f"{cls} {title}".lower()
        if kw and kw not in blob:
            continue
        if not kw and not title:
            continue
        print(f"hwnd={hwnd} pid={pid} tid={tid} vis={int(vis)} class={cls} title={title}")


if __name__ == "__main__":
    main()
