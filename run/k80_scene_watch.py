# -*- coding: utf-8 -*-
"""k80_scene_watch：阳性对照——force102=1 后等下一次 DealGameEnter，看场景投递器 hook 是否命中。

判据链（DealGameEnter 伪代码 reports/login/pseudo/LoginManager__DealGameEnter.c）
  L121 `if (reconnect==0)` → 进分支（本轮 reconnect=0，已满足）
  L167 `if (Check(102))` → `sub_185FBF0A0(...)` 进场景；false → `sub_18697DDF0(...,19,...)`
  ⇒ hookstate.hits 每 +1 = 一次 DealGameEnter；qbstat.forced 每 +1 = 一次 102 被强制 true；
    scene.hits 每 +1 = 一次**真的进了场景投递器**。
  A/B：pass1（force off）scene.hits=0 · pass2（force on）scene.hits 应增长。

用法
  py-run workspace:azupro/raw/azupro/run/k80_scene_watch.py [timeoutSec=200] [pollSec=5]
退出码 0 = scene.hits 增长（进场景投递器被触发）· 1 = 超时
"""
import json
import sys
import time
import urllib.request

AGENT = "http://127.0.0.1:18781"
tmo = float(sys.argv[1]) if len(sys.argv) > 1 else 200.0
poll = float(sys.argv[2]) if len(sys.argv) > 2 else 5.0


def cmd(obj, timeout=10.0):
    req = urllib.request.Request(AGENT + "/cmd", data=json.dumps(obj).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def snap():
    return {
        "hs": cmd({"cmd": "hookstate"}),
        "qb": cmd({"cmd": "qbstat"}),
        "sc": cmd({"cmd": "scene"}),
    }


t0 = time.time()
s0 = snap()
base_cb = s0["hs"].get("hits", 0)
base_force = s0["qb"].get("forced", 0)
base_scene = s0["sc"].get("hits", 0)
print("%s BASE cb=%s force=%s scene=%s on=%s"
      % (time.strftime("%H:%M:%S"), base_cb, base_force, base_scene, s0["qb"].get("on")))

# 打开 force102
try:
    r = cmd({"cmd": "force102", "on": "1"})
    print("force102 on -> %s" % json.dumps(r, ensure_ascii=False))
except Exception as e:
    print("force102 ERR %s" % e)

last = None
while time.time() - t0 < tmo:
    try:
        s = snap()
    except Exception as e:
        print("%s ERR %s" % (time.strftime("%H:%M:%S"), e))
        time.sleep(poll)
        continue
    cb = s["hs"].get("hits", 0)
    fo = s["qb"].get("forced", 0)
    sc = s["sc"].get("hits", 0)
    n102 = s["qb"].get("n102", 0)
    key = (cb, fo, sc, n102)
    if key != last:
        print("%s cb=%s(+%s) force=%s(+%s) scene=%s(+%s) n102=%s | cb.result=%s reconnect=%s b44=%s b52=%s b60=%s data=%s | scene.a2=%s"
              % (time.strftime("%H:%M:%S"), cb, cb - base_cb, fo, fo - base_force, sc, sc - base_scene, n102,
                 s["hs"].get("result"), s["hs"].get("reconnect"), s["hs"].get("b44"), s["hs"].get("b52"),
                 s["hs"].get("b60"), s["hs"].get("data"), s["sc"].get("a2")))
        sys.stdout.flush()
        last = key
    if sc > base_scene:
        print("SCENE_HIT|scene=%s(+%s)|cb=%s(+%s)|force=%s(+%s)|elapsed=%.1fs"
              % (sc, sc - base_scene, cb, cb - base_cb, fo, fo - base_force, time.time() - t0))
        sys.exit(0)
    time.sleep(poll)
print("TIMEOUT|cb=%s(+%s)|force=%s(+%s)|scene=%s(+%s)|elapsed=%.1fs"
      % (cb, cb - base_cb, fo, fo - base_force, sc, sc - base_scene, time.time() - t0))
sys.exit(1)
