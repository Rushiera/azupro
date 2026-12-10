# -*- coding: utf-8 -*-
"""提权常驻 helper：127.0.0.1:18780 HTTP 命令面。

用途（一次 UAC，后续不再逐条弹）：
  - activate：把游戏窗口置前
  - key：SendInput 键盘（VK）
  - type：SendInput Unicode 文本
  - click：客户区坐标点击
  - dump：读游戏进程内存，落解密 metadata
只绑定 127.0.0.1；命令仅本机可用。
"""
import ctypes
import json
import os
import subprocess
import sys
import threading
import time
import traceback
from ctypes import wintypes as wt
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

user32 = ctypes.windll.user32
k32 = ctypes.windll.kernel32

ULONG_PTR = ctypes.c_ulonglong if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_ulong

KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004

GAME_CLASS = "UnityWndClass"
GAME_TITLE = "AzurPromiliaJP"
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(SCRIPT_DIR, "elevated_helper.log")


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wt.WORD),
        ("wScan", wt.WORD),
        ("dwFlags", wt.DWORD),
        ("time", wt.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wt.LONG),
        ("dy", wt.LONG),
        ("mouseData", wt.DWORD),
        ("dwFlags", wt.DWORD),
        ("time", wt.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wt.DWORD), ("wParamL", wt.WORD), ("wParamH", wt.WORD)]


class INPUT(ctypes.Structure):
    class _I(ctypes.Union):
        _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT), ("hi", HARDWAREINPUT)]

    _anonymous_ = ("i",)
    _fields_ = [("type", wt.DWORD), ("i", _I)]


user32.SendInput.argtypes = [wt.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
user32.SendInput.restype = wt.UINT


def log(msg):
    line = str(msg)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def find_game():
    return user32.FindWindowW(GAME_CLASS, GAME_TITLE)


def activate():
    h = find_game()
    if not h:
        return {"ok": False, "error": "game window not found"}
    user32.ShowWindow(h, 9)  # SW_RESTORE
    user32.SetForegroundWindow(h)
    return {"ok": True, "hwnd": h, "foreground": user32.GetForegroundWindow() == h}


def send_key(vk, times=1):
    arr = (INPUT * 2)()
    for _ in range(times):
        arr[0].type = 1
        arr[0].ki.wVk = vk
        arr[0].ki.wScan = 0
        arr[0].ki.dwFlags = 0
        arr[0].ki.time = 0
        arr[0].ki.dwExtraInfo = 0
        arr[1].type = 1
        arr[1].ki.wVk = vk
        arr[1].ki.wScan = 0
        arr[1].ki.dwFlags = KEYEVENTF_KEYUP
        arr[1].ki.time = 0
        arr[1].ki.dwExtraInfo = 0
        user32.SendInput(2, arr, ctypes.sizeof(INPUT))
    return {"ok": True, "vk": vk, "times": times}


def send_unicode(text):
    sent = 0
    for ch in text:
        code = ord(ch)
        arr = (INPUT * 2)()
        arr[0].type = 1
        arr[0].ki.wVk = 0
        arr[0].ki.wScan = code
        arr[0].ki.dwFlags = KEYEVENTF_UNICODE
        arr[0].ki.time = 0
        arr[0].ki.dwExtraInfo = 0
        arr[1].type = 1
        arr[1].ki.wVk = 0
        arr[1].ki.wScan = code
        arr[1].ki.dwFlags = KEYEVENTF_UNICODE | KEYEVENTF_KEYUP
        arr[1].ki.time = 0
        arr[1].ki.dwExtraInfo = 0
        if user32.SendInput(2, arr, ctypes.sizeof(INPUT)) == 2:
            sent += 1
    return {"ok": True, "chars": len(text), "sent": sent}


def click_client(x, y):
    h = find_game()
    if not h:
        return {"ok": False, "error": "game window not found"}
    pt = wt.POINT(int(x), int(y))
    user32.ClientToScreen(h, ctypes.byref(pt))
    user32.SetCursorPos(pt.x, pt.y)
    user32.mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
    user32.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
    return {"ok": True, "client": [x, y], "screen": [pt.x, pt.y]}


def dump_meta(pid, outdir):
    script = os.path.join(SCRIPT_DIR, "dump_metadata.py")
    p = subprocess.run(
        [sys.executable, script, str(pid), outdir],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=600,
    )
    return {
        "ok": p.returncode == 0,
        "returncode": p.returncode,
        "stdout_tail": p.stdout[-4000:],
        "stderr_tail": p.stderr[-2000:],
    }


def close_pid(pid):
    """向指定进程的所有顶层窗口投 WM_CLOSE（helper 以 HIGH 运行，能过 UIPI）。"""
    found = []
    CB = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

    def cb(hwnd, _):
        p = wt.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if p.value == pid:
            found.append(hwnd)
        return True

    user32.EnumWindows(CB(cb), 0)
    posted = []
    for h in found:
        posted.append(bool(user32.PostMessageW(h, 0x0010, 0, 0)))
    return {"ok": True, "pid": pid, "windows": len(found), "posted": posted}


def kill_pid(pid):
    PROCESS_TERMINATE = 0x0001
    h = k32.OpenProcess(PROCESS_TERMINATE, False, pid)
    if not h:
        return {"ok": False, "pid": pid, "error": "OpenProcess %d" % ctypes.get_last_error()}
    ok = bool(k32.TerminateProcess(h, 1))
    k32.CloseHandle(h)
    return {"ok": ok, "pid": pid}


def start_exe(path, args, cwd, wait_window_ms):
    """以 helper 的提权令牌起一个进程（子进程继承 high IL）——「起游戏」的唯一自动化通道。

    为什么必须在 helper 里起：这个游戏要 UAC（high IL）。medium 起的进程表现为
    「进程活、无窗口、无 MJLog、agent 18781 拒连」——`todo #155/#168` 的形态。
    判据：返回 pid + 可选窗口轮询；**进程活不等于引擎起来了**，调用方仍要看新 MJLog /
    agent 18781 / `focus`（历史三次同形态失败）。
    """
    if not path or not os.path.exists(path):
        return {"ok": False, "error": "exe not found", "path": path}
    argv = [path] + [str(a) for a in (args or [])]
    work = cwd or os.path.dirname(path)
    try:
        p = subprocess.Popen(argv, cwd=work, close_fds=True)
    except Exception as e:
        return {"ok": False, "error": "spawn failed: %r" % e}
    try:
        elevated = bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        elevated = None
    out = {
        "ok": True,
        "pid": p.pid,
        "argv": argv,
        "cwd": work,
        "elevated_helper": elevated,
    }
    ms = int(wait_window_ms or 0)
    if ms > 0:
        hwnd = 0
        deadline = time.time() + ms / 1000.0
        while time.time() < deadline:
            h = find_game()
            if h:
                owner = wt.DWORD()
                user32.GetWindowThreadProcessId(h, ctypes.byref(owner))
                if owner.value == p.pid:
                    hwnd = h
                    break
            if p.poll() is not None:
                break
            time.sleep(0.25)
        out["window"] = hwnd
        out["wait_ms"] = ms
    out["exit_code"] = p.poll()
    return out


class Handler(BaseHTTPRequestHandler):
    def _reply(self, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._reply({"ok": True, "pid": os.getpid(), "log": LOG})

    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(n) if n else b"{}"
            req = json.loads(raw.decode("utf-8"))
            cmd = req.get("cmd")
            if cmd == "ping":
                out = {"ok": True, "pid": os.getpid()}
            elif cmd == "activate":
                out = activate()
            elif cmd == "key":
                out = send_key(int(req.get("vk", 13)), int(req.get("times", 1)))
            elif cmd == "type":
                out = send_unicode(str(req.get("text", "")))
            elif cmd == "click":
                out = click_client(int(req.get("x", 0)), int(req.get("y", 0)))
            elif cmd == "dump":
                out = dump_meta(int(req.get("pid", 0)), str(req.get("outdir", "")))
            elif cmd == "close":
                out = close_pid(int(req.get("pid", 0)))
            elif cmd == "start":
                out = start_exe(
                    str(req.get("path", "")),
                    req.get("args") or [],
                    str(req.get("cwd", "") or ""),
                    int(req.get("wait_window_ms", 0) or 0),
                )
            elif cmd == "kill":
                out = kill_pid(int(req.get("pid", 0)))
            else:
                out = {"ok": False, "error": "unknown cmd: %r" % cmd}
            log("REQ %r -> %r" % (req, out))
            self._reply(out)
        except Exception as e:
            log("ERR %r\n%s" % (e, traceback.format_exc()))
            self._reply({"ok": False, "error": str(e)})

    def log_message(self, *a):
        pass


def main():
    log("helper start pid=%d" % os.getpid())
    ThreadingHTTPServer(("127.0.0.1", 18780), Handler).serve_forever()


if __name__ == "__main__":
    main()
