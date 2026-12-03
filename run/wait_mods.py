"""等待 agent 端口就绪后调用 mods，并输出模块清单摘要。

用法：python wait_mods.py [wait_sec]
判据：打印 mods_resp + MODULES/D3D9 段摘要。
"""
import json
import os
import sys
import time
import urllib.request

MODS = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\azur_mods.txt"


def get(url, timeout=3):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def post(body, timeout=40):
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
    wait = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    up = False
    t0 = time.time()
    while time.time() - t0 < wait:
        try:
            st = get("http://127.0.0.1:18781/")
            print(f"agent_up at {round(time.time()-t0,1)}s: {st[:200]}")
            up = True
            break
        except Exception:
            time.sleep(2)
    if not up:
        print("agent_up=0")
        return 1
    time.sleep(1)
    try:
        print("mods_resp=" + post({"cmd": "mods"})[:600])
    except Exception as ex:
        print(f"mods_failed: {ex}")
        return 2
    if os.path.exists(MODS):
        with open(MODS, "r", encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
        print(f"mods_file lines={len(lines)} size={os.path.getsize(MODS)}")
        for ln in lines:
            if ln.startswith("modules=") or ln.startswith("d3d9_refs=") or "D3D9" in ln or "ORDINAL" in ln or "\tNAME" in ln:
                print(ln)
    else:
        print("mods_file_missing")
    return 0


if __name__ == "__main__":
    sys.exit(main())
