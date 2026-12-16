"""watch_game.py：轮询「游戏进程存活 / d3d9 代理文件在位 / ACE 弹窗」三件事，落日志。

用法：watch_game.py <seconds> <interval> <dll_path> <log_path>
输出：每轮一行 `<ts> pids=[..] d3d9=Y|N popups=[..]`，末尾一行汇总。
只读：不做任何删除/写入（除自己的日志）。
"""

import ctypes
import ctypes.wintypes as wt
import os
import sys
import time

k32 = ctypes.windll.kernel32
psapi = ctypes.windll.psapi
user32 = ctypes.windll.user32
CB = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)


def game_pids():
    """用 tasklist 枚举：MEDIUM 进程 OpenProcess 读不到 HIGH 进程的路径，不能用 psapi 路线。"""
    import subprocess

    r = subprocess.run(
        ["C:\\Windows\\System32\\tasklist.exe", "/FI", "IMAGENAME eq AzurPromiliaJP.exe", "/FO", "CSV", "/NH"],
        capture_output=True,
        text=True,
        encoding="mbcs",
        errors="replace",
    )
    out = []
    for line in (r.stdout or "").splitlines():
        if not line.startswith('"'):
            continue
        parts = [p.strip('"') for p in line.split('","')]
        if len(parts) >= 2:
            try:
                out.append(int(parts[1]))
            except Exception:
                pass
    return out


def warn_windows():
    hits = []

    def cb(hwnd, _l):
        if not user32.IsWindowVisible(hwnd):
            return True
        cls = ctypes.create_unicode_buffer(64)
        user32.GetClassNameW(hwnd, cls, 64)
        if cls.value != "#32770":
            return True
        n = user32.GetWindowTextLengthW(hwnd)
        b = ctypes.create_unicode_buffer(n + 2)
        user32.GetWindowTextW(hwnd, b, n + 2)
        t = b.value
        for kw in ("序数", "17026", "游戏文件", "删除", "警告", "ordinal", "Anticheat", "反作弊"):
            if kw in t:
                hits.append(t[:80])
                break
        return True

    user32.EnumWindows(CB(cb), 0)
    return hits


def main() -> int:
    sec = int(sys.argv[1]) if len(sys.argv) > 1 else 300
    interval = int(sys.argv[2]) if len(sys.argv) > 2 else 15
    dll = sys.argv[3] if len(sys.argv) > 3 else r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\d3d9.dll"
    log = sys.argv[4] if len(sys.argv) > 4 else r"D:\Mau\WorkSpace\azupro\raw\azupro\run\watch.log"

    t0 = time.time()
    first_missing = None
    peak_seen = 0
    with open(log, "a", encoding="utf-8") as f:
        while time.time() - t0 < sec:
            ts = time.strftime("%H:%M:%S")
            pids = game_pids()
            exists = os.path.exists(dll)
            pops = warn_windows()
            if pids:
                peak_seen = max(peak_seen, len(pids))
            if not exists and first_missing is None and t0 > 0:
                first_missing = ts
            line = f"{ts} t+{int(time.time()-t0)}s pids={pids} d3d9={'Y' if exists else 'N'} popups={pops}"
            print(line, flush=True)
            f.write(line + "\n")
            f.flush()
            time.sleep(interval)
        summary = (
            f"SUMMARY elapsed={int(time.time()-t0)}s first_d3d9_missing={first_missing} "
            f"max_procs={peak_seen} d3d9_now={'Y' if os.path.exists(dll) else 'N'} "
            f"pids_now={game_pids()}"
        )
        print(summary, flush=True)
        f.write(summary + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
