"""温和关闭游戏：枚举所有 AzurPromiliaJP 进程的顶层窗口，发 WM_CLOSE；必要时对子进程发。

用法：python kill_game_soft.py [wait_sec]
判据：输出 remaining=<n>；n=0 表示已全退。
"""
import ctypes
import ctypes.wintypes as wt
import subprocess
import sys
import time

user32 = ctypes.WinDLL("user32", use_last_error=True)
EnumWindowsProc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
WM_CLOSE = 0x0010


def pids_of():
    r = subprocess.run(["C:\\Windows\\System32\\tasklist.exe", "/FO", "CSV", "/FI", "IMAGENAME eq AzurPromiliaJP.exe"],
                       capture_output=True, text=True, encoding="mbcs", errors="replace")
    out = []
    for line in (r.stdout or "").splitlines():
        parts = [p.strip('"') for p in line.split('","')]
        if len(parts) >= 2 and parts[0].upper().startswith("AZURPROMILIAJP"):
            try:
                out.append(int(parts[1]))
            except Exception:
                pass
    return out


def post_close(pids):
    n = 0

    def cb(hwnd, lparam):
        nonlocal n
        pid = wt.DWORD(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value in pids:
            user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
            n += 1
        return True

    user32.EnumWindows(EnumWindowsProc(cb), 0)
    return n


def main():
    wait = int(sys.argv[1]) if len(sys.argv) > 1 else 15
    pids = pids_of()
    print(f"pids={pids}")
    if not pids:
        print("remaining=0")
        return
    sent = post_close(set(pids))
    print(f"WM_CLOSE sent={sent}")
    t0 = time.time()
    while time.time() - t0 < wait:
        time.sleep(1)
        if not pids_of():
            break
    print(f"remaining={len(pids_of())} after {round(time.time()-t0,1)}s")


if __name__ == "__main__":
    main()
