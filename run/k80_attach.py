# -*- coding: utf-8 -*-
"""k80_attach：盯 18781 的 agent pid——**新进程一出现就立刻装 `hookcb`**，然后等一次 DealGameEnter 命中。

为什么需要「盯 pid 而不是盯自己起的游戏」：其它会话在自己重启游戏做验证时，登录链在起游戏后
~30–40 s 就会走 `LoginManager.DealGameEnter`；等我把游戏起完再手动装 hook 已经错过那一跳。
本脚本只做两件事：只读 `GET /` 判 pid + `hookcb`（安装只读快照 hook），不碰 gate、不碰游戏窗口。

用法
  py-run workspace:azupro/raw/azupro/run/k80_attach.py [watchSec=95] [pollSec=3]
判据
  退出码 0 = 抓到 `hookstate.hits ≥ 1`（四闸字段已出数）
  退出码 3 = 窗口内没有出现新 agent 进程
  退出码 1 = 新进程出现过，但窗口内没等到 DealGameEnter
"""
import json
import sys
import time
import urllib.request

AGENT = "http://127.0.0.1:18781"
watch = float(sys.argv[1]) if len(sys.argv) > 1 else 95.0
poll = float(sys.argv[2]) if len(sys.argv) > 2 else 3.0


def get_root(timeout=2.0):
    with urllib.request.urlopen(AGENT + "/", timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def cmd(obj, timeout=15.0):
    req = urllib.request.Request(AGENT + "/cmd", data=json.dumps(obj).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def cur_pid():
    try:
        return get_root().get("pid")
    except Exception:
        return 0


t0 = time.time()
base = cur_pid()
print("%s base_pid=%s watch=%.0fs" % (time.strftime("%H:%M:%S"), base, watch))
attached = None
new_seen = False
while time.time() - t0 < watch:
    p = cur_pid()
    if p and p != base and p != attached:
        print("%s NEWPID %s（旧 %s）→ hookcb" % (time.strftime("%H:%M:%S"), p, base))
        new_seen = True
        try:
            r = cmd({"cmd": "hookcb"})
            print("  hookcb %s" % json.dumps(r, ensure_ascii=False))
            if r.get("ok"):
                attached = p
            else:
                attached = p  # 安装失败也不重复刷屏
        except Exception as e:
            print("  hookcb ERR %s" % e)
            attached = p
    if attached:
        try:
            hs = cmd({"cmd": "hookstate"})
            if (hs.get("hits") or 0) >= 1:
                print("HIT|hits=%s|result=%s|msg=%s|data=%s|reconnect=%s|b44=%s|b52=%s|b60=%s|snap=%s"
                      % (hs.get("hits"), hs.get("result"), hs.get("msg"), hs.get("data"),
                         hs.get("reconnect"), hs.get("b44"), hs.get("b52"), hs.get("b60"), hs.get("snap")))
                sys.exit(0)
        except Exception as e:
            print("  hookstate ERR %s" % e)
            attached = None
    time.sleep(poll)

print("--- 窗口末：pid=%s attached=%s new_seen=%s elapsed=%.0fs"
      % (cur_pid(), attached, new_seen, time.time() - t0))
sys.exit(1 if new_seen else 3)
