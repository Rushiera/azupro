# -*- coding: utf-8 -*-
"""post_hold：用 PostMessage 给游戏窗口发 WM_KEYDOWN/WM_KEYUP（**不抢前台**）。

为什么要这条通道（2026-12-05 03:47 实测教训）：
  · SendInput 写死「当前前台窗口」；Rushiera 正在用 QQ，前台在注入瞬间被抢回 →
    按键可能打进她的聊天输入框（危险），且游戏收不到。
  · PostMessage 直接把消息投给目标 hwnd，不需要前台、不影响别的窗口；
    前提只是发送方完整性 ≥ 目标（本轮 hold_key 自证 HIGH，游戏 HIGH）。

用法：
  py-run workspace:azupro/raw/azupro/run/post_hold.py --vk 87 --ms 3000 [--pid 34780]
判据：回执 post_down/post_up 均为 true，且**保持期间** agent 侧 `GetIsIdle()` 变 0 / 位置变化。
"""
import ctypes
import json
import os
import sys
import time
from ctypes import wintypes as wt

RUN = os.path.dirname(os.path.abspath(__file__))
TITLE = "AzurPromiliaJP"
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
user32 = ctypes.windll.user32

argv = sys.argv[1:]
opt = {"vk": 87, "ms": 3000, "pid": 0, "tag": time.strftime("%H%M%S")}
i = 0
while i < len(argv):
    if argv[i] in ("--vk", "--ms", "--pid") and i + 1 < len(argv):
        opt[argv[i][2:]] = int(argv[i + 1]); i += 2
    elif argv[i] == "--tag" and i + 1 < len(argv):
        opt["tag"] = argv[i + 1]; i += 2
    else:
        i += 1

OUT = os.path.join(RUN, "post_hold_%s.json" % opt["tag"])
res = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "vk": opt["vk"], "ms": opt["ms"]}

hwnd = user32.FindWindowW(None, TITLE)
res["hwnd"] = hwnd
if not hwnd:
    res["ok"] = False
    res["error"] = "window not found"
else:
    gpid = wt.DWORD(0)
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(gpid))
    res["game_pid"] = gpid.value
    scan = user32.MapVirtualKeyW(opt["vk"], 0)
    down_lp = 1 | (scan << 16)
    up_lp = 1 | (scan << 16) | 0xC0000000
    res["scan"] = scan
    res["foreground_at_start"] = (user32.GetForegroundWindow() == hwnd)
    d = bool(user32.PostMessageW(hwnd, WM_KEYDOWN, opt["vk"], down_lp))
    res["post_down"] = d
    t0 = time.time()
    time.sleep(opt["ms"] / 1000.0)
    u = bool(user32.PostMessageW(hwnd, WM_KEYUP, opt["vk"], up_lp))
    res["post_up"] = u
    res["held_ms"] = int((time.time() - t0) * 1000)
    res["foreground_at_end"] = (user32.GetForegroundWindow() == hwnd)
    res["ok"] = bool(d and u)

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(res, f, ensure_ascii=False, indent=1)
print(json.dumps(res, ensure_ascii=False))
