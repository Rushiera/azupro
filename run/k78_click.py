# -*- coding: utf-8 -*-
"""k78_click：延迟后点击游戏窗口客户区 (100,100) 并置前（Unity 后台不推进登录链，实测判据）。

用法：k78_click.py [delaySec] [x] [y]
判据：activate 回执 foreground=true → 窗口已在前台
"""
import json
import sys
import time
import urllib.request

HELPER = "http://127.0.0.1:18780/"
delay = float(sys.argv[1]) if len(sys.argv) > 1 else 25.0
x = int(sys.argv[2]) if len(sys.argv) > 2 else 100
y = int(sys.argv[3]) if len(sys.argv) > 3 else 100


def post(cmd):
    req = urllib.request.Request(
        HELPER,
        data=json.dumps(cmd).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=10) as r:
        return r.read().decode("utf-8", "replace")


time.sleep(delay)
print("click", post({"cmd": "click", "x": x, "y": y}))
print("activate", post({"cmd": "activate"}))
