# -*- coding: utf-8 -*-
"""k80_ab2：pass2 阳性对照——force102=1 后等 scene 投递器 hook 命中（合一脚本）。

背景：pass1（force off）已读——hookstate.hits=1 · result=0 · data 非空 ·
reconnect=0/b44=0/b52=0/b60=0（全 false）· Check(102) 自然 last102=0（false）。
本脚本开 force102=1 → 下一次 DealGameEnter 的 L167 Check(102) 被强制 true → 应调
sub_185FBF0A0（场景投递器）→ scene.hits 增长。这验证「Check(102) 是进场景的闸」。

判据：scene.hits 从 base 增长，且 qbstat.forced 从 base 增长（同一跳）。
"""
import json
import sys
import time
import urllib.request

AGENT = "http://127.0.0.1:18781"
HELPER = "http://127.0.0.1:18780/"
watch = float(sys.argv[1]) if len(sys.argv) > 1 else 150.0
click_after = float(sys.argv[2]) if len(sys.argv) > 2 else 25.0


def get_root(timeout=2.0):
    with urllib.request.urlopen(AGENT + "/", timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def cmd(obj, timeout=10.0):
    req = urllib.request.Request(AGENT + "/cmd", data=json.dumps(obj).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def helper(obj, timeout=10.0):
    req = urllib.request.Request(HELPER, data=json.dumps(obj).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def wait_pid(tmo=60):
    t = time.time()
    while time.time() - t < tmo:
        try:
            j = get_root()
            if j.get("game_assembly") and "AZUPRO_JP" in (j.get("module") or ""):
                return j
        except Exception:
            pass
        time.sleep(1.5)
    return None


def snap():
    return (cmd({"cmd": "hookstate"}), cmd({"cmd": "qbstat"}), cmd({"cmd": "scene"}))


t0 = time.time()
self_started = False
root = wait_pid(tmo=45)
if not root:
    # 无游戏 → 自己起一局（proc-start 在此环境常超时但进程真起，故用 subprocess 直起）
    import subprocess
    exe = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP.exe"
    gdir = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP"
    print("%s SELF_START %s" % (time.strftime("%H:%M:%S"), exe))
    subprocess.Popen([exe, "-start=azurpromilia_launcher"], cwd=gdir,
                     creationflags=subprocess.CREATE_NEW_CONSOLE)
    self_started = True
    root = wait_pid(tmo=60)
if not root:
    print("ERR|NO_AGENT|60s 内无游戏 agent")
    sys.exit(3)
print("%s AGENT pid=%s ga=%s self_started=%s"
      % (time.strftime("%H:%M:%S"), root.get("pid"), root.get("game_assembly"), self_started))

# 装 hook（每进程都要重装）+ force on
for name, obj in (("hookcb", {"cmd": "hookcb"}),
                  ("hookscene", {"cmd": "hookscene"}),
                  ("force102", {"cmd": "force102", "on": "1"})):
    try:
        print("%s %s -> %s" % (time.strftime("%H:%M:%S"), name,
                               json.dumps(cmd(obj), ensure_ascii=False)))
    except Exception as e:
        print("%s %s ERR %s" % (time.strftime("%H:%M:%S"), name, e))

base = snap()
b_cb, b_qb, b_sc = base[0].get("hits", 0), base[1].get("forced", 0), base[2].get("hits", 0)
print("%s BASE cb=%s force=%s scene=%s on=%s"
      % (time.strftime("%H:%M:%S"), b_cb, b_qb, b_sc, base[1].get("on")))

# 置前（起游戏后 ~25 s）
wait = click_after - (time.time() - t0)
if wait > 0:
    time.sleep(wait)
try:
    print("%s click=%s activate=%s" % (time.strftime("%H:%M:%S"),
          json.dumps(helper({"cmd": "click", "x": 100, "y": 100})),
          json.dumps(helper({"cmd": "activate"}))))
except Exception as e:
    print("%s HELPER ERR %s" % (time.strftime("%H:%M:%S"), e))

last = None
while time.time() - t0 < watch:
    try:
        hs, qb, sc = snap()
    except Exception as e:
        print("%s ERR %s" % (time.strftime("%H:%M:%S"), e))
        time.sleep(5)
        continue
    key = (hs.get("hits"), qb.get("n102"), qb.get("forced"), sc.get("hits"))
    if key != last:
        print("%s cb=%s(+%s r=%s recon=%s) n102=%s force=%s(+%s) scene=%s(+%s a2=%s) at=%sms"
              % (time.strftime("%H:%M:%S"), hs.get("hits"), hs.get("hits", 0) - b_cb, hs.get("result"),
                 hs.get("reconnect"), qb.get("n102"), qb.get("forced"), qb.get("forced", 0) - b_qb,
                 sc.get("hits"), sc.get("hits", 0) - b_sc, sc.get("a2"), hs.get("at_ms")))
        sys.stdout.flush()
        last = key
    if sc.get("hits", 0) > b_sc:
        print("SCENE_HIT|scene=%s(+%s)|force=%s(+%s)|cb=%s(+%s)|elapsed=%.1fs"
              % (sc.get("hits"), sc.get("hits", 0) - b_sc, qb.get("forced"),
                 qb.get("forced", 0) - b_qb, hs.get("hits"), hs.get("hits", 0) - b_cb,
                 time.time() - t0))
        sys.exit(0)
    time.sleep(5)
print("TIMEOUT|cb=%s(+%s)|n102=%s|force=%s(+%s)|scene=%s(+%s)|elapsed=%.1fs"
      % (hs.get("hits"), hs.get("hits", 0) - b_cb, qb.get("n102"), qb.get("forced"),
         qb.get("forced", 0) - b_qb, sc.get("hits"), sc.get("hits", 0) - b_sc, time.time() - t0))
sys.exit(1)
