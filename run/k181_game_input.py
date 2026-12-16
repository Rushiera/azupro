# -*- coding: utf-8 -*-
"""k181_game_input（todo #121）：向游戏窗口注入输入，并先自证「输入通道是否合法」。

为什么需要自证：游戏是 HIGH 完整性（提权）进程，UIPI 会挡低完整性进程的 SendInput。
所以本脚本先读出游戏进程的完整性级别，再决定走哪条通道：
  · 游戏 Medium  → 本进程 SendInput 直接可用（hold 真按）
  · 游戏 High    → 走提权 helper（127.0.0.1:18780）的 `key`（一次性 down+up 的 tap）
                   或失败态单列为 `blocked`（不把「按不动」当成「不可操作」）

用法：
  py-run workspace:azupro/raw/azupro/run/k181_game_input.py --mode probe
  py-run workspace:azupro/raw/azupro/run/k181_game_input.py --mode tap  --vk 87 --times 10 --gap 120
  py-run workspace:azupro/raw/azupro/run/k181_game_input.py --mode hold --vk 87 --ms 1500
  py-run workspace:azupro/raw/azupro/run/k181_game_input.py --mode click --x 480 --y 300   # helper 客户区点击
判据：回执里 `integrity` / `channel` / `sent` 三件；真正效果看 k180（位置）与 gate 11073（上行帧）。
"""
import ctypes
import json
import sys
import time
import urllib.request
from ctypes import wintypes as wt

HELPER = "http://127.0.0.1:18780/"
TITLE = "AzurPromiliaJP"
user32 = ctypes.windll.user32
k32 = ctypes.windll.kernel32

KEYEVENTF_KEYUP = 0x0002
ULONG_PTR = ctypes.c_ulonglong if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_ulong

argv = sys.argv[1:]
opt = {"mode": "probe", "vk": 87, "times": 10, "gap": 120, "ms": 1500, "x": 480, "y": 300}
i = 0
while i < len(argv):
    a = argv[i]
    if a in ("--mode", "--vk", "--times", "--gap", "--ms", "--x", "--y") and i + 1 < len(argv):
        opt[a[2:]] = int(argv[i + 1]) if a not in ("--mode",) else argv[i + 1]
        i += 2
    else:
        i += 1


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD),
                ("time", wt.DWORD), ("dwExtraInfo", ULONG_PTR)]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wt.LONG), ("dy", wt.LONG), ("mouseData", wt.DWORD),
                ("dwFlags", wt.DWORD), ("time", wt.DWORD), ("dwExtraInfo", ULONG_PTR)]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wt.DWORD), ("wParamL", wt.WORD), ("wParamH", wt.WORD)]


class INPUT(ctypes.Structure):
    class _I(ctypes.Union):
        _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT), ("hi", HARDWAREINPUT)]

    _anonymous_ = ("i",)
    _fields_ = [("type", wt.DWORD), ("i", _I)]


# 🔴 2026-12-05 判例：INPUT 在 x64 上必须是 40 B（含 MOUSEINPUT 撑到 32 B 的 union）。
# 早期只给了 24 B 的 union → sizeof=32 → SendInput 回 0（ERROR_INVALID_PARAMETER 87），
# 被误读成「UIPI 挡了 medium 进程」——那是假信号，不是权限问题。


user32.SendInput.argtypes = [wt.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
user32.SendInput.restype = wt.UINT


def helper(cmd, timeout=10.0):
    data = json.dumps(cmd).encode("utf-8")
    req = urllib.request.Request(HELPER, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def find_hwnd():
    return user32.FindWindowW(None, TITLE)


def game_pid(hwnd):
    pid = wt.DWORD(0)
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value


adv = ctypes.windll.advapi32
adv.GetSidSubAuthorityCount.argtypes = [ctypes.c_void_p]
adv.GetSidSubAuthorityCount.restype = ctypes.POINTER(ctypes.c_ubyte)
adv.GetSidSubAuthority.argtypes = [ctypes.c_void_p, wt.DWORD]
adv.GetSidSubAuthority.restype = ctypes.POINTER(ctypes.c_ulong)


def integrity(pid):
    """返回 medium/high/system/unknown + RID（实现抄 run/proc_integrity.py 的已验证版）。"""
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    TOKEN_QUERY = 0x0008
    TokenIntegrityLevel = 25
    h = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not h:
        return {"ok": False, "error": "OpenProcess %d" % ctypes.get_last_error()}
    try:
        tok = wt.HANDLE()
        if not adv.OpenProcessToken(h, TOKEN_QUERY, ctypes.byref(tok)):
            return {"ok": False, "error": "OpenProcessToken %d" % ctypes.get_last_error()}
        try:
            size = wt.DWORD(0)
            adv.GetTokenInformation(tok, TokenIntegrityLevel, None, 0, ctypes.byref(size))
            buf = (ctypes.c_byte * size.value)()
            if not adv.GetTokenInformation(tok, TokenIntegrityLevel, buf, size, ctypes.byref(size)):
                return {"ok": False, "error": "GetTokenInformation %d" % ctypes.get_last_error()}
            sid_ptr = ctypes.cast(buf, ctypes.POINTER(ctypes.c_void_p))[0]
            n = adv.GetSidSubAuthorityCount(ctypes.c_void_p(sid_ptr))[0]
            rid = adv.GetSidSubAuthority(ctypes.c_void_p(sid_ptr), n - 1)[0]
        finally:
            k32.CloseHandle(tok)
    finally:
        k32.CloseHandle(h)
    return {"ok": True, "rid": rid,
            "level": ("system" if rid >= 0x4000 else "high" if rid >= 0x3000
                      else "medium" if rid >= 0x2000 else "low" if rid >= 0x1000 else "untrusted")}


def send_down(vk):
    arr = (INPUT * 1)()
    arr[0].type = 1
    arr[0].i.ki.wVk = vk
    arr[0].i.ki.dwFlags = 0
    return user32.SendInput(1, arr, ctypes.sizeof(INPUT))


def send_up(vk):
    arr = (INPUT * 1)()
    arr[0].type = 1
    arr[0].i.ki.wVk = vk
    arr[0].i.ki.dwFlags = KEYEVENTF_KEYUP
    return user32.SendInput(1, arr, ctypes.sizeof(INPUT))


def ensure_fg(hwnd):
    """确保游戏是前台：helper activate 优先，失败再走 AttachThreadInput 解锁（bring_game 同法）。
    失败必须出声——盲目 SendInput 会把按键打进别的窗口。"""
    if user32.GetForegroundWindow() == hwnd:
        return {"ok": True, "via": "already"}
    try:
        helper({"cmd": "activate"})
    except Exception as e:
        pass
    if user32.GetForegroundWindow() == hwnd:
        return {"ok": True, "via": "helper"}
    user32.keybd_event(0x12, 0, 0, 0)  # VK_MENU down（解锁前台锁）
    fg_hwnd = user32.GetForegroundWindow()
    fg_tid = user32.GetWindowThreadProcessId(fg_hwnd, None)
    my_tid = k32.GetCurrentThreadId()
    attached = bool(user32.AttachThreadInput(fg_tid, my_tid, True))
    user32.ShowWindow(hwnd, 9)
    user32.SetForegroundWindow(hwnd)
    user32.BringWindowToTop(hwnd)
    user32.SetFocus(hwnd)
    if attached:
        user32.AttachThreadInput(fg_tid, my_tid, False)
    user32.keybd_event(0x12, 0, 0x0002, 0)
    time.sleep(0.2)
    return {"ok": user32.GetForegroundWindow() == hwnd, "via": "attach", "attached": attached}


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    hwnd = find_hwnd()
    out = {"mode": opt["mode"], "hwnd": hwnd}
    if not hwnd:
        out["error"] = "window not found（游戏未起 / 标题不是 %s）" % TITLE
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 1
    pid = game_pid(hwnd)
    integ = integrity(pid)
    out["pid"] = pid
    out["integrity"] = integ
    fg = user32.GetForegroundWindow() == hwnd

    mode = opt["mode"]
    try:
        pa = helper({"cmd": "activate"})
        out["activate"] = pa
    except Exception as e:
        out["activate"] = {"ok": False, "error": repr(e)[:120]}
    fg2 = user32.GetForegroundWindow() == hwnd
    out["foreground_before"] = fg
    out["foreground_after_activate"] = fg2

    if mode == "probe":
        out["channel"] = "none"
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0

    fg3 = ensure_fg(hwnd)
    out["ensure_fg"] = fg3
    if not fg3.get("ok"):
        out["channel"] = "aborted"
        out["error"] = "foreground not acquired —— 本轮不发送输入（盲发会打进别的窗口）"
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 2

    if mode == "tap":
        rid = integ.get("rid") or 0
        # tap 走 helper（HIGH）：低完整性进程的 SendInput 会被 UIPI 挡
        sent = []
        try:
            for k in range(opt["times"]):
                sent.append(helper({"cmd": "key", "vk": opt["vk"], "times": 1}))
                time.sleep(opt["gap"] / 1000.0)
            out["channel"] = "helper_tap"
            out["sent"] = sent[:3] + (["..."] if len(sent) > 3 else [])
            out["count"] = len(sent)
        except Exception as e:
            out["channel"] = "helper_tap"
            out["error"] = repr(e)[:160]
        # 同时记录低完整性直发是否成功（对照：回执 != 被接受；0 多半是参数错，不是被挡）
        ctypes.set_last_error(0)
        out["direct_sendinput_down"] = send_down(opt["vk"])
        out["direct_err_down"] = ctypes.get_last_error()
        ctypes.set_last_error(0)
        out["direct_sendinput_up"] = send_up(opt["vk"])
        out["direct_err_up"] = ctypes.get_last_error()
        out["input_struct_size"] = ctypes.sizeof(INPUT)
        out["integrity_rid"] = rid

    elif mode == "hold":
        # 低完整性 hold（若游戏是 High，UIPI 会丢弃；这里作为**对照**，不当作判据）
        d = send_down(opt["vk"])
        time.sleep(opt["ms"] / 1000.0)
        u = send_up(opt["vk"])
        out["channel"] = "direct_hold"
        out["sent"] = {"down": d, "up": u, "ms": opt["ms"]}
        out["note"] = "游戏若为 High，本通道被 UIPI 丢弃；判据看 k180 位置是否变化"

    elif mode == "click":
        out["channel"] = "helper_click"
        out["sent"] = helper({"cmd": "click", "x": opt["x"], "y": opt["y"]})

    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
