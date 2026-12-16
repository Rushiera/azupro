"""替换游戏 dwmapi.dll 为带 mods 命令的新版，启动游戏，调用 mods 拿模块清单。

前置：游戏必须已退出（本脚本不杀进程）。
用法：python swap_mods.py
判据：输出 swapped=1 / agent_up=1 / mods=<summary>；结果文件 game:.../azur_mods.txt。
"""
import ctypes
import ctypes.wintypes as wt
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request

ROOT = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP"
EXE = os.path.join(ROOT, "AzurPromiliaJP.exe")
DWM = os.path.join(ROOT, "dwmapi.dll")
NEW = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\dwmapi_mods.dll"
BAK = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\dwmapi.orig.dll"
MODS = os.path.join(ROOT, "azur_mods.txt")


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def game_running():
    r = subprocess.run(["C:\\Windows\\System32\\tasklist.exe", "/FI", "IMAGENAME eq AzurPromiliaJP.exe"],
                       capture_output=True, text=True, encoding="mbcs", errors="replace")
    return "AzurPromiliaJP.exe" in (r.stdout or "")


def post_cmd(body, timeout=20):
    req = urllib.request.Request("http://127.0.0.1:18781/cmd",
                                 data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def main():
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:
        pass
    print(f"game_running={game_running()}")
    if game_running():
        print("ABORT: game still running, close it first")
        return 2
    if not os.path.exists(NEW):
        print("ABORT: new dll missing")
        return 2
    if not os.path.exists(BAK):
        shutil.copy2(DWM, BAK)
        print(f"backup -> {BAK} sha={sha(BAK)[:16]}")
    shutil.copy2(NEW, DWM)
    print(f"swapped sha={sha(DWM)[:16]} size={os.path.getsize(DWM)}")

    p = subprocess.Popen([EXE, "-start=azurpromilia_launcher"], cwd=ROOT)
    print(f"launched pid={p.pid}")

    up = False
    t0 = time.time()
    while time.time() - t0 < 70:
        try:
            with urllib.request.urlopen("http://127.0.0.1:18781/", timeout=2) as r:
                st = r.read().decode("utf-8", "replace")
            print(f"agent_up at {round(time.time()-t0,1)}s: {st[:160]}")
            up = True
            break
        except Exception:
            time.sleep(2)
    if not up:
        print("agent_up=0")
        return 3

    time.sleep(2)
    try:
        resp = post_cmd({"cmd": "mods"}, timeout=30)
        print(f"mods_resp={resp[:400]}")
    except Exception as ex:
        print(f"mods_call_failed: {ex}")
        return 4
    if os.path.exists(MODS):
        print(f"mods_file size={os.path.getsize(MODS)}")
    else:
        print("mods_file_missing")
    print("done")


if __name__ == "__main__":
    sys.exit(main() or 0)
