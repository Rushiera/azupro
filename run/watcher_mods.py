"""等游戏退出 → 替换 dwmapi.dll 为新版（带 mods 命令）→ 启动游戏 → 调 mods → 写结果。

用法：python watcher_mods.py [wait_sec]
判据：结果写 run/mods_result.json；日志 run/watcher_mods.log。
"""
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
OUT = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\mods_result.json"
LOG = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\watcher_mods.log"


def plog(s):
    line = f"{time.strftime('%H:%M:%S')} {s}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def game_pids():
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


def post_cmd(body, timeout=30):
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
    wait = int(sys.argv[1]) if len(sys.argv) > 1 else 600
    if os.path.exists(LOG):
        os.remove(LOG)
    res = {}
    plog(f"waiting for game exit (max {wait}s), pids={game_pids()}")
    t0 = time.time()
    while time.time() - t0 < wait:
        if not game_pids():
            break
        time.sleep(3)
    res["game_exited_after"] = round(time.time() - t0, 1)
    if game_pids():
        plog("TIMEOUT: game still running")
        res["error"] = "timeout_game_still_running"
        with open(OUT, "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=2)
        return

    time.sleep(4)
    if not os.path.exists(BAK):
        shutil.copy2(DWM, BAK)
        plog(f"backup -> {BAK} sha={sha(BAK)[:16]}")
    shutil.copy2(NEW, DWM)
    res["swapped_sha"] = sha(DWM)[:16]
    res["swapped_size"] = os.path.getsize(DWM)
    plog(f"swapped sha={res['swapped_sha']} size={res['swapped_size']}")

    p = subprocess.Popen([EXE, "-start=azurpromilia_launcher"], cwd=ROOT)
    plog(f"launched pid={p.pid}")
    res["launched_pid"] = p.pid

    up = False
    t1 = time.time()
    while time.time() - t1 < 70:
        try:
            with urllib.request.urlopen("http://127.0.0.1:18781/", timeout=2) as r:
                st = r.read().decode("utf-8", "replace")
            res["agent_state"] = st[:400]
            plog(f"agent_up at {round(time.time()-t1,1)}s")
            up = True
            break
        except Exception:
            time.sleep(2)
    res["agent_up"] = up
    if not up:
        plog("agent_up=0")
        with open(OUT, "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=2)
        return

    time.sleep(2)
    try:
        resp = post_cmd({"cmd": "mods"}, timeout=40)
        res["mods_resp"] = resp[:800]
        plog(f"mods_resp={resp[:200]}")
    except Exception as ex:
        res["mods_error"] = str(ex)
        plog(f"mods_call_failed {ex}")

    if os.path.exists(MODS):
        res["mods_file_size"] = os.path.getsize(MODS)
        with open(MODS, "r", encoding="utf-8", errors="replace") as f:
            head = f.read().splitlines()
        res["mods_head"] = head[:6]
        res["d3d9_section"] = [ln for ln in head if "D3D9" in ln or "ORDINAL" in ln or "NAME" in ln][:40]
        plog(f"mods_file size={res['mods_file_size']} lines={len(head)}")
    else:
        res["mods_file_missing"] = True
        plog("mods_file_missing")

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    plog("done")


if __name__ == "__main__":
    main()
