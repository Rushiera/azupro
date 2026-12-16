"""验证 B 方案：IFEO VerifierDlls 注入 early_patch.dll 后，启动游戏是否还弹「找不到序数」/ ACE 提示。

用法：python verify_b.py
判据：结果 run/verify_b.json；游戏目录 early_patch.log 出现记录 = 注入生效。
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
PATCHLOG = os.path.join(ROOT, "early_patch.log")
OUT = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\verify_b.json"
PROG = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\verify_b.log"

user32 = ctypes.WinDLL("user32", use_last_error=True)
EnumWindowsProc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

KEYS = ["序数", "ordinal", "AntiCheat", "反作弊", "删除文件", "d3d9.dll 上"]


def plog(s):
    line = f"{time.strftime('%H:%M:%S')} {s}"
    print(line, flush=True)
    with open(PROG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def pids():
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


def hit_windows():
    res = []

    def cb(hwnd, lparam):
        n = user32.GetWindowTextLengthW(hwnd)
        if n == 0:
            return True
        buf = ctypes.create_unicode_buffer(n + 2)
        user32.GetWindowTextW(hwnd, buf, n + 2)
        t = buf.value
        low = t.lower()
        if any(k.lower() in low for k in KEYS):
            pid = wt.DWORD(0)
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            res.append({"title": t, "pid": pid.value})
        return True

    user32.EnumWindows(EnumWindowsProc(cb), 0)
    return res


def main():
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:
        pass
    if os.path.exists(PROG):
        os.remove(PROG)
    if os.path.exists(PATCHLOG):
        os.remove(PATCHLOG)
        plog("old patch log removed")

    res = {}
    p = subprocess.Popen([EXE, "-start=azurpromilia_launcher"], cwd=ROOT)
    res["launched_pid"] = p.pid
    plog(f"launched pid={p.pid}")

    t0 = time.time()
    hits = []
    started = False
    while time.time() - t0 < 90:
        if not started and pids():
            started = True
            res["started_at"] = round(time.time() - t0, 1)
            plog(f"game started at {res['started_at']}s")
        h = hit_windows()
        if h and not hits:
            hits = h
            res["window_at"] = round(time.time() - t0, 1)
            plog(f"WINDOW: {json.dumps(h, ensure_ascii=False)}")
            break
        time.sleep(2)
    res["hit_windows"] = hits
    res["game_started"] = started

    if os.path.exists(PATCHLOG):
        with open(PATCHLOG, "r", encoding="utf-8", errors="replace") as f:
            res["patch_log"] = f.read()[-2000:]
        plog("patch log present")
    else:
        res["patch_log_missing"] = True
        plog("patch log MISSING")

    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    plog("done")


if __name__ == "__main__":
    main()
