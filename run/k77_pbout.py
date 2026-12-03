# -*- coding: utf-8 -*-
"""轮询 18781 的 pbout 直到非 running（或超时），打印结果。用法：k77_pbout.py [timeoutSec]"""
import json
import sys
import time
import urllib.request

AGENT = "http://127.0.0.1:18781"
tmo = int(sys.argv[1]) if len(sys.argv) > 1 else 60


def post(cmd):
    req = urllib.request.Request(
        AGENT + "/cmd",
        data=json.dumps(cmd).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=10) as r:
        return r.read().decode("utf-8", "replace")


t0 = time.time()
n = 0
while time.time() - t0 < tmo:
    n += 1
    try:
        r = post({"cmd": "pbout"})
    except Exception as e:
        print("ERR|%s|@%.1fs" % (str(e)[:80], time.time() - t0))
        time.sleep(2.0)
        continue
    if r.strip() != "running":
        print("DONE|polls=%d|elapsed=%.1fs" % (n, time.time() - t0))
        print(r)
        sys.exit(0)
    time.sleep(1.5)
print("TIMEOUT|polls=%d|%.0fs 仍 running" % (n, tmo))
sys.exit(1)
