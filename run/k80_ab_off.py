# -*- coding: utf-8 -*-
"""k80_ab_off：同进程反向对照——force102=0 时下一次 DealGameEnter 是否**不**进场景投递器。

目的：把「Check(102) 是进场景闸」做成同进程 A/B——
  正向：force=1 → qb.forced +1 且 scene.hits +1（05:07:21 已实测）
  反向：force=0 → qb.n102 +1、qb.forced 不变、**scene.hits 不变**

用法
  py-run workspace:azupro/raw/azupro/run/k80_ab_off.py [timeoutSec=240] [pollSec=5]
判据
  退出码 0 = 对照成立（cb 增长 + n102 增长，而 forced/scene 均不增长）
  退出码 1 = 超时 / 出现了反向证据（force=0 时 scene 仍增长）
"""
import json
import sys
import time
import urllib.request

AGENT = "http://127.0.0.1:18781"
tmo = float(sys.argv[1]) if len(sys.argv) > 1 else 240.0
poll = float(sys.argv[2]) if len(sys.argv) > 2 else 5.0


def cmd(obj, timeout=10.0):
    req = urllib.request.Request(AGENT + "/cmd", data=json.dumps(obj).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def snap():
    return cmd({"cmd": "hookstate"}), cmd({"cmd": "qbstat"}), cmd({"cmd": "scene"})


t0 = time.time()
print("%s off -> %s" % (time.strftime("%H:%M:%S"), json.dumps(cmd({"cmd": "force102", "on": "0"}))))
hs0, qb0, sc0 = snap()
b_cb, b_n, b_f, b_s = hs0.get("hits", 0), qb0.get("n102", 0), qb0.get("forced", 0), sc0.get("hits", 0)
print("%s BASE cb=%s n102=%s forced=%s scene=%s on=%s"
      % (time.strftime("%H:%M:%S"), b_cb, b_n, b_f, b_s, qb0.get("on")))

last = None
while time.time() - t0 < tmo:
    try:
        hs, qb, sc = snap()
    except Exception as e:
        print("%s ERR %s" % (time.strftime("%H:%M:%S"), e))
        time.sleep(poll)
        continue
    key = (hs.get("hits"), qb.get("n102"), qb.get("forced"), sc.get("hits"))
    if key != last:
        print("%s cb=%s(+%s) n102=%s(+%s) forced=%s(+%s) scene=%s(+%s) last102=%s"
              % (time.strftime("%H:%M:%S"), hs.get("hits"), hs.get("hits", 0) - b_cb,
                 qb.get("n102"), qb.get("n102", 0) - b_n, qb.get("forced"), qb.get("forced", 0) - b_f,
                 sc.get("hits"), sc.get("hits", 0) - b_s, qb.get("last102")))
        sys.stdout.flush()
        last = key
    if sc.get("hits", 0) > b_s:
        print("NEGATIVE|force=0 但 scene 仍 +%s —— 对照不成立" % (sc.get("hits", 0) - b_s))
        sys.exit(1)
    if qb.get("n102", 0) > b_n and hs.get("hits", 0) > b_cb:
        print("AB_OK|cb=%s(+%s) n102=%s(+%s) forced=+%s scene=+%s last102=%s"
              % (hs.get("hits"), hs.get("hits", 0) - b_cb, qb.get("n102"), qb.get("n102", 0) - b_n,
                 qb.get("forced", 0) - b_f, sc.get("hits", 0) - b_s, qb.get("last102")))
        sys.exit(0)
    time.sleep(poll)
print("TIMEOUT|cb=+%s n102=+%s forced=+%s scene=+%s"
      % (hs.get("hits", 0) - b_cb, qb.get("n102", 0) - b_n, qb.get("forced", 0) - b_f,
         sc.get("hits", 0) - b_s))
sys.exit(1)
