# -*- coding: utf-8 -*-
"""离线口径自检：用独立进程加载 agent dll，跑 `selftest`——不需要游戏、不需要 gate、不占 32001。

为什么可行：agent 的启动链是 `.CRT$XCU` → agent_thread →（等 GameAssembly 最多 20 s）→
install_hooks(ws2_32) → http_thread(18781)。`selftest` 只用 ws2_32 + std socket，不碰 il2cpp，
所以任意宿主进程都能验口径。

用法
  py-run workspace:azupro/raw/azupro/run/selftest_host.py --ver v8
  py-run workspace:azupro/raw/azupro/run/selftest_host.py --ver v8 --wait 90

判据（自己起的 agent 才算数）
  ① `GET /` 返回的 pid == 本进程 pid（否则打到游戏进程里的旧 agent → unknown_cmd）
  ② `selftest.pass == true`
  ③ 逐项增量与期望一致（rxPkts +4 / rxBytes +227 / rx48 +3 / rx83 +1 / tcpPkts >= +1 / rxFromNull 0）
退出码：0 全过 · 3 等不到空闲 18781 · 4 agent 未起 · 5 判据未过
"""
import ctypes
import json
import os
import subprocess
import sys
import time
import urllib.request

RUN = os.path.dirname(os.path.abspath(__file__))
AGENT_DIR = os.path.join(os.path.dirname(RUN), "agent")
GAME_EXE = "AzurPromiliaJP.exe"


def post_json(path, obj, timeout=25.0):
    data = json.dumps(obj).encode("utf-8")
    req = urllib.request.Request("http://127.0.0.1:18781" + path, data=data,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def get_root(timeout=2.0):
    with urllib.request.urlopen("http://127.0.0.1:18781/", timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def port_busy():
    try:
        get_root(1.0)
        return True
    except Exception:
        return False


def game_running():
    try:
        r = subprocess.run(["C:\\Windows\\System32\\tasklist.exe", "/FI",
                            "IMAGENAME eq " + GAME_EXE],
                           capture_output=True, timeout=20)
        return GAME_EXE in (r.stdout or b"").decode("mbcs", "replace")
    except Exception:
        return True


def main(argv):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    argv = [a.strip('"').strip("'") for a in argv]

    ver = "v8"
    wait = 100
    for i, a in enumerate(argv):
        if a == "--ver" and i + 1 < len(argv):
            ver = argv[i + 1]
        if a == "--wait" and i + 1 < len(argv):
            try:
                wait = int(argv[i + 1])
            except Exception:
                pass

    dll = os.path.join(AGENT_DIR, "dwmapi_mods_%s.dll" % ver)
    if not os.path.exists(dll):
        print("ERR|DLL_MISSING|%s" % dll)
        return 2
    print("dll   : %s (%d B)" % (os.path.basename(dll), os.path.getsize(dll)))

    # 1) 等「18781 空闲 且 无游戏进程」——两个条件都要，否则可能撞上启动中的游戏
    t_end = time.time() + wait
    while time.time() < t_end:
        if not port_busy() and not game_running():
            break
        time.sleep(2.0)
    else:
        print("BLOCK|STILL_BUSY|等 %ds：18781 或游戏进程仍被占（本脚本不与游戏轮次重叠）" % wait)
        return 3

    # 2) 加载 dll（触发 .CRT$XCU → agent_thread）
    print("load  : %s" % os.path.basename(dll))
    try:
        ctypes.WinDLL(dll)
    except Exception as e:
        print("ERR|LOAD_FAIL|%s" % e)
        return 4

    # 3) 等自己的 agent 起来（GameAssembly 等 20 s，所以最多给 40 s）
    me = os.getpid()
    info = None
    t_end = time.time() + 40
    while time.time() < t_end:
        try:
            info = get_root(1.5)
            if info.get("pid") == me:
                break
            info = None
        except Exception:
            pass
        time.sleep(0.8)
    if not info:
        print("ERR|AGENT_NOT_UP|40s 内未监听或 pid 不是本进程（%d）" % me)
        return 4
    print("agent : pid=%s（= 本进程 %d）" % (info.get("pid"), me))

    # 4) 口径自检
    try:
        r = post_json("/cmd", {"cmd": "selftest"})
    except Exception as e:
        print("ERR|SELFTEST_FAIL|%s" % e)
        return 5
    print(json.dumps(r, ensure_ascii=False, indent=2))

    if not r.get("ok"):
        print("ERR|SELFTEST_ERR|%s" % r.get("error") or r)
        return 5
    if not r.get("pass"):
        print("FAIL|SELFTEST|口径不符 —— 先修口径，不做实验")
        return 5
    print("PASS|SELFTEST|rxPkts +%s / rxBytes +%s / tcpPkts +%s"
          % (next(i["delta"] for i in r["items"] if i["name"] == "rxPkts"),
             next(i["delta"] for i in r["items"] if i["name"] == "rxBytes"),
             next(i["delta"] for i in r["items"] if i["name"] == "tcpPkts")))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
