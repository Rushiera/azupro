# -*- coding: utf-8 -*-
"""k77：等 agent 起来 + 引擎就绪（fields SCEnterGameType 成功），不占端口、不写任何状态。

判据：
  ① AGENT_UP    —— 18781 回 ok=true（附 pid / game_assembly）
  ② FIELDS_OK   —— fields Protocal.Cs SCEnterGameType 回执里含 enterType（= 引擎已就绪且类可读）
退出码：0 = 两条都达成；1 = agent 未起；2 = fields 未就绪
"""
import json
import sys
import time
import urllib.request

AGENT = "http://127.0.0.1:18781"


def get(path="/"):
    with urllib.request.urlopen(AGENT + path, timeout=3) as r:
        return r.read().decode("utf-8", "replace")


def post(cmd):
    req = urllib.request.Request(
        AGENT + "/cmd",
        data=json.dumps(cmd).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=8) as r:
        return r.read().decode("utf-8", "replace")


t0 = time.time()
while time.time() - t0 < 60:
    try:
        j = json.loads(get("/"))
        if j.get("ok"):
            print("AGENT_UP", json.dumps(j, ensure_ascii=False))
            break
    except Exception:
        pass
    time.sleep(1)
else:
    print("NO_AGENT")
    sys.exit(1)

while time.time() - t0 < 105:
    try:
        r = post({"cmd": "fields", "ns": "Protocal.Cs", "name": "SCEnterGameType"})
        if "enterType" in r:
            print("FIELDS_OK", r[:400])
            print("ELAPSED %.1fs" % (time.time() - t0))
            sys.exit(0)
        print("fields_wait", r[:120])
    except Exception as e:
        print("fields_err", str(e)[:120])
    time.sleep(2)

print("NO_FIELDS")
sys.exit(2)
