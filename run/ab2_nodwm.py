"""A/B（长观察版）：移走 dwmapi.dll 启动游戏，观察 240 s——弹窗 / MJLog 新文件 / 进程存活 / 退出码。

结束时：杀游戏 → 恢复 dwmapi.dll → 写结果。全程写日志到 run/ab2_progress.log。
用法：python ab2_nodwm.py
判据：有「序数」窗口 = 与 dwmapi 无关；无弹窗且 MJLog 新增 = 与 dwmapi 相关；进程早退 = 启动失败。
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
LOGDIR = os.path.join(ROOT, "PersistentDataPath", "Log")
OUT = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\ab2_nodwm.json"
PROGRESS = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\ab2_progress.log"

user32 = ctypes.WinDLL("user32", use_last_error=True)
EnumWindowsProc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)


def plog(s):
    line = f"{time.strftime('%H:%M:%S')} {s}"
    print(line, flush=True)
    with open(PROGRESS, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def kill_game():
    k = subprocess.run(["C:\\Windows\\System32\\taskkill.exe", "/IM", "AzurPromiliaJP.exe", "/F"],
                       capture_output=True, text=True)
    return k.returncode


def game_running():
    r = subprocess.run(["C:\\Windows\\System32\\tasklist.exe", "/FI", "IMAGENAME eq AzurPromiliaJP.exe"],
                       capture_output=True, text=True, encoding="mbcs", errors="replace")
    return "AzurPromiliaJP.exe" in (r.stdout or "")


def ordinal_windows():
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


def mjlog_snapshot():
    try:
        return set(os.listdir(LOGDIR))
    except Exception:
        return set()


def main():
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:
        pass
    if os.path.exists(PROGRESS):
        os.remove(PROGRESS)
    keep = len(sys.argv) > 1 and sys.argv[1].lower() == "keep"
    result = {"steps": [], "mode": "keep_dwm" if keep else "no_dwm"}
    before = mjlog_snapshot()
    result["mjlog_before"] = len(before)

    if not os.path.exists(DWM):
        plog("DWM_MISSING_ABORT")
        return
    plog(f"kill_before rc={kill_game()}")
    time.sleep(5)
    if not keep:
        os.rename(DWM, BAK)
        plog("renamed dwmapi.dll -> .bak")
    else:
        plog("keep dwmapi.dll in place")

    p = subprocess.Popen([EXE, "-start=azurpromilia_launcher"], cwd=ROOT)
    result["launched_pid"] = p.pid
    plog(f"launched pid={p.pid}")

    t0 = time.time()
    popup = None
    started = False
    last_alive = True
    exited_at = None
    newmj = []
    while time.time() - t0 < 240:
        alive = game_running()
        if alive and not started:
            started = True
            result["started_at"] = round(time.time() - t0, 1)
            plog(f"game_started_at={result['started_at']}s")
        if last_alive and not alive:
            exited_at = round(time.time() - t0, 1)
            result["exited_at"] = exited_at
            plog(f"game_exited_at={exited_at}s")
        last_alive = alive
        hits = ordinal_windows()
        if hits and not popup:
            popup = {"at": round(time.time() - t0, 1), "hits": hits}
            plog(f"POPUP at {popup['at']}s: {json.dumps(hits, ensure_ascii=False)}")
            break
        newmj = sorted(mjlog_snapshot() - before)
        if newmj and not result.get("new_mjlog_at"):
            result["new_mjlog_at"] = round(time.time() - t0, 1)
            plog(f"new_mjlog at {result['new_mjlog_at']}s: {newmj}")
        if not alive and exited_at is not None:
            break
        time.sleep(2)

    result["ordinal_popup"] = popup
    result["game_started"] = started
    result["new_mjlog"] = newmj
    plog(f"summary popup={popup is not None} started={started} exited_at={exited_at} newmj={newmj}")

    plog(f"kill_after rc={kill_game()}")
    time.sleep(3)
    if not keep and os.path.exists(BAK) and not os.path.exists(DWM):
        os.rename(BAK, DWM)
        plog("restored dwmapi.dll")
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    plog("done")


if __name__ == "__main__":
    main()
