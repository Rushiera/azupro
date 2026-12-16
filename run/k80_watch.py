# -*- coding: utf-8 -*-
"""k80_watch：只读轮询 agent 的 hookstate / qbstat，等 DealGameEnter 命中（不碰游戏、不碰 gate）。

用在「hook 已装好、只等下一次 5001」的场合：客户端到 gate 后每 1–3 min 整链重试一次，
每次重试都会走 `LoginManager.DealGameEnter(result, msg)` → 命中一次。

用法
  py-run workspace:azupro/raw/azupro/run/k80_watch.py [timeoutSec=200] [intervalSec=8]
判据
  退出码 0 = 命中（hits ≥ 1 且 reconnect/b44/b52/b60 至少读到一次快照）
  退出码 1 = 超时（未命中）
"""
import json
import sys
import time
import urllib.request

AGENT = "http://127.0.0.1:18781"
tmo = int(sys.argv[1]) if len(sys.argv) > 1 else 200
iv = float(sys.argv[2]) if len(sys.argv) > 2 else 8.0


def cmd(obj, timeout=10.0):
    req = urllib.request.Request(AGENT + "/cmd", data=json.dumps(obj).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


t0 = time.time()
last = None
while time.time() - t0 < tmo:
    try:
        hs = cmd({"cmd": "hookstate"})
        qb = cmd({"cmd": "qbstat"})
    except Exception as e:
        print("%s ERR %s" % (time.strftime("%H:%M:%S"), e))
        time.sleep(iv)
        continue
    key = (hs.get("hits"), qb.get("n102"), qb.get("forced"))
    if key != last:
        print("%s hits=%s result=%s msg=%s reconnect=%s b44=%s b52=%s b60=%s data=%s | qb n102=%s forced=%s last102=%s on=%s at_ms=%s"
              % (time.strftime("%H:%M:%S"), hs.get("hits"), hs.get("result"), hs.get("msg"),
                 hs.get("reconnect"), hs.get("b44"), hs.get("b52"), hs.get("b60"), hs.get("data"),
                 qb.get("n102"), qb.get("forced"), qb.get("last102"), qb.get("on"), hs.get("at_ms")))
        sys.stdout.flush()
        last = key
    if (hs.get("hits") or 0) >= 1:
        print("HIT|hits=%s|reconnect=%s|b44=%s|b52=%s|b60=%s|data=%s|snap=%s|elapsed=%.1fs"
              % (hs.get("hits"), hs.get("reconnect"), hs.get("b44"), hs.get("b52"), hs.get("b60"),
                 hs.get("data"), hs.get("snap"), time.time() - t0))
        sys.exit(0)
    time.sleep(iv)
print("TIMEOUT|hits=%s|elapsed=%.1fs" % ((last or ("?",))[0], time.time() - t0))
sys.exit(1)
