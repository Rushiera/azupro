# -*- coding: utf-8 -*-
"""k77b：起游戏后分阶段等待（MJLog 生成 → pagePlatformLogin → fields 可读），全程监控部署件 SHA。

为什么这样设计（G-观测面 §三 阶段矩阵）：
  - 引擎加载早期调 il2cpp API 会阻塞（il2cpp 元数据锁被主线程持有）→ 必须等到平台登录页再调
  - `proc-start ready=port` 会命中他人端口（判例）→ 不用 ready，自己核 pid 与 MJLog
  - 并行会话会按进程名清理 / 换部署件（2026-12-04 实测）→ 每轮检查 dwmapi.dll SHA，变化即 ALERT

退出码：0 = fields 就绪；3 = 到平台登录页但 fields 未就绪；4 = 无 MJLog（引擎前失败）；5 = 无 agent
"""
import glob
import hashlib
import json
import os
import sys
import time
import urllib.request

GAME = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP"
LOG_DIR = os.path.join(GAME, "PersistentDataPath", "Log")
DWM = os.path.join(GAME, "dwmapi.dll")
AGENT = "http://127.0.0.1:18781"
LIMIT = 105.0


def sha8(p):
    try:
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for b in iter(lambda: f.read(1 << 20), b""):
                h.update(b)
        return h.hexdigest().upper()[:16]
    except Exception as e:
        return "ERR:%s" % str(e)[:40]


def new_logs(t0):
    out = []
    for p in glob.glob(os.path.join(LOG_DIR, "MJLog_*.log")):
        try:
            if os.path.getctime(p) >= t0 - 3:
                out.append(p)
        except OSError:
            pass
    return sorted(out)


def grep_last(p, pat, limit_bytes=400000):
    try:
        with open(p, "rb") as f:
            data = f.read()
        tail = data[-limit_bytes:]
        return pat.encode() in tail
    except OSError:
        return False


def agent_root():
    with urllib.request.urlopen(AGENT + "/", timeout=3) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def post(cmd):
    req = urllib.request.Request(
        AGENT + "/cmd",
        data=json.dumps(cmd).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=8) as r:
        return r.read().decode("utf-8", "replace")


def main():
    t0 = time.time()
    base_sha = sha8(DWM)
    print("START t0=%.0f dwmapi=%s" % (t0, base_sha))
    seen_log = False
    seen_login = False
    log_path = None
    agent_pid = None
    while time.time() - t0 < LIMIT:
        cur = sha8(DWM)
        if cur != base_sha:
            print("ALERT|DWMAPI_CHANGED|%s -> %s @%.0fs" % (base_sha, cur, time.time() - t0))
            base_sha = cur
        if not seen_log:
            logs = new_logs(t0)
            if logs:
                log_path = logs[-1]
                seen_log = True
                print("MJLOG|%s|%dB @%.0fs" % (os.path.basename(log_path),
                                               os.path.getsize(log_path), time.time() - t0))
        if log_path and not seen_login:
            if grep_last(log_path, "pagePlatformLogin"):
                seen_login = True
                print("PLATFORM_LOGIN @%.0fs" % (time.time() - t0))
        if agent_pid is None:
            try:
                j = agent_root()
                agent_pid = j.get("pid")
                print("AGENT|pid=%s uptime=%s @%.0fs" % (agent_pid, j.get("uptime_ms"),
                                                        time.time() - t0))
            except Exception:
                pass
        if seen_login and agent_pid:
            break
        time.sleep(2.0)

    if not seen_log:
        print("VERDICT|NO_MJLOG|游戏未到引擎（%.0fs 内无新 MJLog）" % (time.time() - t0))
        return 4
    if not agent_pid:
        print("VERDICT|NO_AGENT|有 MJLog 但 18781 不可达")
        return 5
    if not seen_login:
        print("VERDICT|NO_PLATFORM_LOGIN|%.0fs 内未见 pagePlatformLogin" % (time.time() - t0))
        return 3

    # 平台登录页之后才调 il2cpp API
    while time.time() - t0 < LIMIT:
        try:
            r = post({"cmd": "fields", "ns": "Protocal.Cs", "name": "SCEnterGameType"})
            if "enterType" in r:
                print("FIELDS_OK", r[:400])
                print("ELAPSED %.1fs" % (time.time() - t0))
                return 0
            print("fields_wait", r[:100])
        except Exception as e:
            print("fields_err", str(e)[:100])
        time.sleep(2.0)
    print("VERDICT|PLATFORM_OK_BUT_FIELDS_NOT_READY")
    return 3


if __name__ == "__main__":
    sys.exit(main())
