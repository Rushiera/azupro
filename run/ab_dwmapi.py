"""A/B 实验：移走 dwmapi.dll 后启动游戏，观察是否仍出现「找不到序数」弹框。

流程：杀游戏 → dwmapi.dll 改名 .bak → 启动游戏 → 轮询窗口 100 s → 记录 → 杀游戏 → 恢复 dwmapi.dll。
用法：python ab_dwmapi.py
判据：弹框出现 = 与 dwmapi 无关；不出现 = 与 dwmapi 相关。
"""
import ctypes
import ctypes.wintypes as wt
import json
import os
import subprocess
import sys
import time

ROOT = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP"
EXE = os.path.join(ROOT, "AzurPromiliaJP.exe")
DWM = os.path.join(ROOT, "dwmapi.dll")
BAK = os.path.join(ROOT, "dwmapi.dll.bak")
OUT = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\ab_dwmapi.json"

user32 = ctypes.WinDLL("user32", use_last_error=True)
EnumWindowsProc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)


def kill_game():
    k = subprocess.run(["C:\\Windows\\System32\\taskkill.exe", "/IM", "AzurPromiliaJP.exe", "/F"],
                       capture_output=True, text=True)
    return k.returncode


def find_ordinal_windows():
    hits = []

    def cb(hwnd, lparam):
        n = user32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(n + 2)
        user32.GetWindowTextW(hwnd, buf, n + 2)
        t = buf.value
        if "序数" in t or "ordinal" in t.lower():
            pid = wt.DWORD(0)
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            hits.append({"title": t, "pid": pid.value})
        return True

    user32.EnumWindows(EnumWindowsProc(cb), 0)
    return hits


def game_running():
    r = subprocess.run(["C:\\Windows\\System32\\tasklist.exe", "/FI", "IMAGENAME eq AzurPromiliaJP.exe"],
                       capture_output=True, text=True, encoding="mbcs", errors="replace")
    return "AzurPromiliaJP.exe" in (r.stdout or "")


def main():
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:
        pass
    log = {"steps": []}

    def step(s):
        print(s)
        log["steps"].append(s)

    if not os.path.exists(DWM):
        step("DWM_MISSING")
        return
    step(f"kill rc={kill_game()}")
    time.sleep(5)
    os.rename(DWM, BAK)
    step("renamed dwmapi.dll -> dwmapi.dll.bak")

    p = subprocess.Popen([EXE, "-start=azurpromilia_launcher"], cwd=ROOT)
    log["launched_pid"] = p.pid
    step(f"launched pid={p.pid}")

    t0 = time.time()
    found = None
    started = False
    while time.time() - t0 < 80:
        if not started and game_running():
            started = True
            log["game_started_at"] = round(time.time() - t0, 1)
            step(f"game process detected at {log['game_started_at']}s")
        hits = find_ordinal_windows()
        if hits:
            found = {"at": round(time.time() - t0, 1), "hits": hits}
            break
        time.sleep(2)
    log["ordinal_popup"] = found
    log["game_started"] = started
    step(f"popup={json.dumps(found, ensure_ascii=False)} started={started}")

    step(f"kill rc={kill_game()}")
    time.sleep(3)
    if os.path.exists(BAK):
        os.rename(BAK, DWM)
        step("restored dwmapi.dll")
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(log, f, ensure_ascii=False, indent=2)
    step("done")


if __name__ == "__main__":
    main()
