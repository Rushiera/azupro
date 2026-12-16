"""等游戏退出 → 放 d3d9.dll 代理 → 启动 → 观察「找不到序数」是否消失 + 读代理日志。

用法：python watcher_d3d9.py [wait_sec]
判据：结果 run/d3d9_result.json；代理日志 游戏根/d3d9_proxy.log。
"""
import ctypes
import ctypes.wintypes as wt
import json
import os
import shutil
import subprocess
import sys
import time

ROOT = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP"
EXE = os.path.join(ROOT, "AzurPromiliaJP.exe")
SRC = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\d3d9_proxy.dll"
DST = os.path.join(ROOT, "d3d9.dll")
LOG = os.path.join(ROOT, "d3d9_proxy.log")
OUT = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\d3d9_result.json"
PROG = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\watcher_d3d9.log"

user32 = ctypes.WinDLL("user32", use_last_error=True)
EnumWindowsProc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)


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


def main():
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:
        pass
    wait = int(sys.argv[1]) if len(sys.argv) > 1 else 600
    if os.path.exists(PROG):
        os.remove(PROG)
    res = {}
    plog(f"waiting exit, pids={pids()}")
    t0 = time.time()
    while time.time() - t0 < wait:
        if not pids():
            break
        time.sleep(3)
    res["exit_after"] = round(time.time() - t0, 1)
    if pids():
        plog("TIMEOUT")
        res["error"] = "timeout"
        json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        return
    time.sleep(4)

    if os.path.exists(DST):
        shutil.copy2(DST, DST + ".bak")
        plog("existing d3d9.dll backed up")
    shutil.copy2(SRC, DST)
    res["placed"] = DST
    res["placed_size"] = os.path.getsize(DST)
    plog(f"placed d3d9 proxy size={res['placed_size']}")

    p = subprocess.Popen([EXE, "-start=azurpromilia_launcher"], cwd=ROOT)
    res["launched_pid"] = p.pid
    plog(f"launched pid={p.pid}")

    found = None
    t1 = time.time()
    while time.time() - t1 < 90:
        hits = ordinal_windows()
        if hits:
            found = {"at": round(time.time() - t1, 1), "hits": hits}
            plog(f"POPUP at {found['at']}s")
            break
        time.sleep(2)
    res["popup"] = found
    plog(f"popup={found is not None}")

    time.sleep(2)
    if os.path.exists(LOG):
        with open(LOG, "r", encoding="utf-8", errors="replace") as f:
            txt = f.read()
        res["proxy_log_size"] = len(txt)
        res["proxy_log"] = txt[-4000:]
        plog(f"proxy_log size={len(txt)}")
    else:
        res["proxy_log_missing"] = True
        plog("proxy_log missing")

    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    plog("done")


if __name__ == "__main__":
    main()
