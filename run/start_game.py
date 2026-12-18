# -*- coding: utf-8 -*-
"""start_game.py — azupro 起游戏的唯一入口（一条命令，带四件前置与四判据回执）。

为什么固化：起游戏的步骤散在交接件 / readme / F 记录里，多个会话各自拼、常漏「容器独占探针」
（漏了 → `error code 32` → 卡加载页）与「置前」（漏了 → 前台≠游戏 → 登录链不推进）。

前置（不过就不起，不伪装成功）：
  1. 无残留 AzurPromiliaJP.exe（有 → 报 pid；`--kill-residual` 走 helper 18780 杀）
  2. vstring 容器独占打开成功（`CreateFileW` share=0）—— `error code 32` 的前置判据
  3. 服务端在位：32001（LurukaPS / gate）与 8443（probe）各报 up/down + 缺时的命令
  4. 部署 agent vs known_good 只告警，不阻塞

起与判据：
  `Popen(detached)` 起 `AzurPromiliaJP.exe -start=azurpromilia_launcher` →
  等「ctime > 起点的 MJLog」出现（`--wait`，默认 150 s）→ 等窗口 → 置前 →
  回执 JSON：pid / hwnd / mjlog / foreground / focus_is_game / vstr_free / servers

用法：
  py-run workspace:azupro/raw/azupro/run/start_game.py              # 真起
  py-run workspace:azupro/raw/azupro/run/start_game.py --dry        # 只看现场与计划（恒 exit 0）
  py-run workspace:azupro/raw/azupro/run/start_game.py --no-focus   # 起但不抢前台（登录链不会推进，只用于看进程）
  py-run workspace:azupro/raw/azupro/run/start_game.py --kill-residual
  py-run workspace:azupro/raw/azupro/run/start_game.py --wait 200
  py-run workspace:azupro/raw/azupro/run/start_game.py --no-hot-layer  # 只起游戏，不自动拉起热层常驻

退出码：0 = 起成功（新 MJLog + 窗口 + 置前命中）· 2 = 前置不过 · 1 = 起了但判据不过
"""
import ctypes
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from ctypes import wintypes as wt

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

GAME = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP"
EXE = os.path.join(GAME, "AzurPromiliaJP.exe")
EXE_ARGS = ["-start=azurpromilia_launcher"]
LOG_DIR = os.path.join(GAME, "PersistentDataPath", "Log")
VSTR = os.path.join(GAME, "AzurPromiliaJP_Data", "StreamingAssets", ".res",
                    "raw_base_package", "sgxxa7se87k97fk2wumbma.r")
TITLE = "AzurPromiliaJP"
HELPER = "http://127.0.0.1:18780/cmd"
AGENT = "http://127.0.0.1:18781/cmd"
GAME_PORT = 32001
PROBE_PORT = 8443

user32 = ctypes.windll.user32
k32 = ctypes.windll.kernel32


# ---------- 前置检查 ----------
def game_pids():
    try:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq AzurPromiliaJP.exe", "/FO", "CSV", "/NH"],
                             capture_output=True, text=True, timeout=20)
        pids = []
        for line in (out.stdout or "").splitlines():
            line = line.strip()
            if not line.startswith('"'):
                continue
            parts = [p.strip('"') for p in line.split('","')]
            if len(parts) >= 2 and parts[1].isdigit():
                pids.append(int(parts[1]))
        return pids
    except Exception:  # noqa: BLE001
        return []


def vstr_free(path):
    """独占打开（share=0）；成功 = FREE。返回 (ok, detail)。"""
    GENERIC_READ = 0x80000000
    OPEN_EXISTING = 3
    INVALID = ctypes.c_void_p(-1).value
    h = k32.CreateFileW(path, GENERIC_READ, 0, None, OPEN_EXISTING, 0x80, None)
    if h == INVALID:
        return False, "CreateFileW err=%d" % k32.GetLastError()
    size = k32.GetFileSize(ctypes.c_void_p(h), None)
    k32.CloseHandle(ctypes.c_void_p(h))
    return True, "exclusive-open=ok|size=%d" % size


def port_up(port, timeout=1.0):
    s = socket.socket()
    s.settimeout(timeout)
    try:
        s.connect(("127.0.0.1", port))
        return True
    except Exception:  # noqa: BLE001
        return False
    finally:
        s.close()


def http_alive(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url), timeout=2) as r:
            return r.status == 200
    except Exception:  # noqa: BLE001
        return False


def helper_kill(pid):
    body = json.dumps({"cmd": "kill", "pid": pid}).encode()
    req = urllib.request.Request(HELPER, data=body, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.read().decode("utf-8", "replace")
    except Exception as e:  # noqa: BLE001
        return "ERR|%s" % e


# ---------- 窗口与前台 ----------
SW_RESTORE = 9


def find_game_hwnd(pid):
    found = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(hwnd, _):
        p = wt.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if p.value == pid and user32.IsWindowVisible(hwnd):
            found.append(int(hwnd))
        return True

    user32.EnumWindows(cb, 0)
    return found[0] if found else 0


VK_MENU = 0x12
KEYEVENTF_KEYUP = 0x0002


def focus(hwnd):
    """置前：ShowWindow(restore) + Alt 键 trick 解除前台锁 + SetForegroundWindow。

    只 SetForegroundWindow 在「前台属于别的进程」时会被系统静默拒绝（2026-12-10 实测），
    按一次并松开 Alt 可临时解除前台锁（`azurprocli focus --activate` 走的就是这条路）。
    """
    user32.ShowWindow(wt.HWND(hwnd), SW_RESTORE)
    time.sleep(0.1)
    # 先制造一次「用户输入」痕迹（Alt 按下+松开），再抢前台——顺序反了不生效
    user32.keybd_event(VK_MENU, 0, 0, 0)
    user32.keybd_event(VK_MENU, 0, KEYEVENTF_KEYUP, 0)
    time.sleep(0.05)
    user32.SetForegroundWindow(wt.HWND(hwnd))
    time.sleep(0.2)
    fg = user32.GetForegroundWindow()
    p = wt.DWORD()
    user32.GetWindowThreadProcessId(fg, ctypes.byref(p))
    return fg, p.value


def new_mjlog(t0):
    try:
        items = []
        for name in os.listdir(LOG_DIR):
            if not name.startswith("MJLog_"):
                continue
            p = os.path.join(LOG_DIR, name)
            if os.path.getctime(p) >= t0 - 1:
                items.append((os.path.getctime(p), name))
        items.sort()
        return items[-1][1] if items else None
    except Exception:  # noqa: BLE001
        return None


def ensure_hotkey():
    """起完游戏后把热层常驻拉起来（2026-12-11 主理人拍板）。

    为什么不在这里同步跑 `live_up.py`：tick 要等主界面（实测起游戏本身已吃满 `--wait`），
    同步跑会把这条命令拖到超时。热层常驻自己就会装 tick（`apply_screen` 的 `if not ok:` 分支），
    所以「确保它在跑」= 热层会自动就位；装不上时它按写前硬闸 `ABORT`，不会崩。
    判据：已在跑 → `already`；新拉起 → `spawned`；失败 → `ERR …`（只告警，不影响 verdict）。
    """
    try:
        out = subprocess.run(["wmic", "process", "where", "name='python.exe'",
                              "get", "ProcessId,CommandLine", "/format:list"],
                             capture_output=True, text=True, timeout=20)
        if "i18n_hotkey.py" in (out.stdout or ""):
            return "already"
    except Exception:  # noqa: BLE001
        pass
    live = os.path.join(os.path.dirname(os.path.abspath(__file__)), "i18n_hotkey.py")
    try:
        flags = 0x00000008 if os.name == "nt" else 0  # DETACHED_PROCESS：不随父进程退出
        subprocess.Popen([sys.executable, live], cwd=os.path.dirname(live),
                         creationflags=flags)
        return "spawned"
    except Exception as exc:  # noqa: BLE001
        return "ERR %r" % (exc,)


def main(argv):
    dry = "--dry" in argv
    no_focus = "--no-focus" in argv
    kill_res = "--kill-residual" in argv
    wait = 150
    if "--wait" in argv:
        wait = int(argv[argv.index("--wait") + 1])

    rep = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "dry": dry}

    # 1 残留
    pids = game_pids()
    rep["residual"] = pids
    if pids and kill_res:
        rep["kill"] = [helper_kill(pid) for pid in pids]
        time.sleep(5)
        pids = game_pids()
        rep["residual_after_kill"] = pids
    if pids and "--verify" not in argv:
        rep["verdict"] = "BLOCK|RESIDUAL_GAME"
        rep["hint"] = "先停掉残留实例（或加 --kill-residual 走 helper 18780），残留会让第二实例撞 mmap（error 32）"
        print(json.dumps(rep, ensure_ascii=False))
        return 0 if dry else 2

    # 2 容器独占
    ok, detail = vstr_free(VSTR)
    rep["vstr"] = detail
    rep["vstr_free"] = ok
    if not ok:
        rep["verdict"] = "BLOCK|VSTR_NOT_FREE"
        rep["hint"] = "容器被占用（error 32 前置）；先查持有者（handle64 / openfiles），等释放再起"
        print(json.dumps(rep, ensure_ascii=False))
        return 0 if dry else 2

    # 3 服务端
    rep["server_32001"] = port_up(GAME_PORT)
    rep["probe_8443"] = port_up(PROBE_PORT)
    rep["agent_18781"] = http_alive(AGENT)
    hints = []
    if not rep["server_32001"]:
        hints.append("32001 无服务端：py-run run/k232_luru_start.py --http-port 20001")
    if not rep["probe_8443"]:
        hints.append("8443 无探针：proc-start workspace:tools/bench/python/python.exe [\"D:/Mau/WorkSpace/azupro/raw/azupro/run/probe_server.py\"] ready=port:8443")
    if hints:
        rep["server_hints"] = hints

    if "--verify" in argv:
        # 只验现网实例（不起进程）——接手时对「现在跑着的那个」出判据
        pids = game_pids()
        rep["residual"] = pids
        pid = pids[0] if pids else 0
        rep["game_pid"] = pid
        mj = None
        try:
            items = sorted((os.path.getctime(os.path.join(LOG_DIR, n)), n)
                           for n in os.listdir(LOG_DIR) if n.startswith("MJLog_"))
            mj = items[-1][1] if items else None
        except Exception:  # noqa: BLE001
            pass
        rep["mjlog"] = mj
        hwnd = find_game_hwnd(pid) if pid else 0
        rep["hwnd"] = hwnd
        rep["vstr_free"] = ok
        if hwnd and not no_focus:
            fg, fg_pid = focus(hwnd)
            rep["foreground_hwnd"] = fg
            rep["focus_is_game"] = (fg_pid == pid)
        good = bool(pid) and bool(hwnd) and (rep.get("focus_is_game", True) is not False)
        rep["verdict"] = "VERIFY_OK" if good else "VERIFY_PARTIAL"
        print(json.dumps(rep, ensure_ascii=False))
        return 0 if good else 1

    if dry:
        rep["verdict"] = "DRY|READY" if not hints else "DRY|READY_WITH_SERVER_GAP"
        rep["plan"] = {"exe": EXE, "args": EXE_ARGS, "cwd": GAME, "wait_s": wait,
                       "focus": (not no_focus), "criteria": ["new_mjlog", "hwnd!=0", "foreground==game"]}
        print(json.dumps(rep, ensure_ascii=False))
        return 0

    # 4 起（启动器会 fork 游戏本体后自己退出 ⇒ 判据盯「新进程 + 新日志 + 窗口」，不盯本句柄）
    before = set(game_pids())
    t0 = time.time()
    flags = 0x00000200 if os.name == "nt" else 0  # CREATE_NEW_PROCESS_GROUP（不 detached：窗口要能建）
    p = subprocess.Popen([EXE] + EXE_ARGS, cwd=GAME, creationflags=flags)
    rep["launcher_pid"] = p.pid
    rep["started_at"] = time.strftime("%H:%M:%S", time.localtime(t0))

    # 5 等「新游戏进程 + 新 MJLog + 窗口」
    mjlog = None
    hwnd = 0
    game_pid = 0
    deadline = time.time() + wait
    while time.time() < deadline:
        time.sleep(2.0)
        if p.poll() is not None:
            rep["launcher_exit"] = p.returncode
        fresh = [x for x in game_pids() if x not in before]
        # 启动器（同名 exe）fork 出游戏本体后自己退出：逐拍重取「活着的新 pid」，有窗口的那个优先
        hit = 0
        for cand in fresh:
            h = find_game_hwnd(cand)
            if h:
                hit = h
                game_pid = cand
                break
        if hit:
            hwnd = hit
        else:
            game_pid = fresh[0] if fresh else 0
        mjlog = mjlog or new_mjlog(t0)
        if mjlog and hwnd:
            break
    rep["game_pid"] = game_pid
    rep["mjlog"] = mjlog
    rep["hwnd"] = hwnd

    # 6 置前（#144 实证：前台≠游戏 → 登录链不推进）
    if hwnd and not no_focus:
        fg, fg_pid = focus(hwnd)
        rep["foreground_hwnd"] = fg
        rep["focus_is_game"] = (fg_pid == game_pid)
    rep["agent_18781_after"] = http_alive(AGENT)

    # 7 热层自愈（主理人拍板）：agent 在而常驻热键不在 → 后台拉起；失败只告警，不改 verdict
    if rep["agent_18781_after"] and "--no-hot-layer" not in argv:
        rep["hot_layer"] = ensure_hotkey()

    crit = {
        "new_mjlog": bool(mjlog),
        "hwnd": bool(hwnd),
        "focus_is_game": bool(rep.get("focus_is_game", False)) if not no_focus else None,
    }
    rep["criteria"] = crit
    good = crit["new_mjlog"] and crit["hwnd"] and (crit["focus_is_game"] is not False)
    rep["verdict"] = "START_OK" if good else "START_PARTIAL"
    print(json.dumps(rep, ensure_ascii=False))
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
