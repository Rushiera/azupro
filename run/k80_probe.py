# -*- coding: utf-8 -*-
"""k80_probe：一轮内做完「进场景三闸」实验（agent ≥ v16hook-a 才有 hookcb/hookstate/force102/qbstat）。

背景（交接件 §13.3-1 / todo #75）
- `LoginManager.DealGameEnter(result, msg)` 的 `msg` 上挂着四闸字段：
  `data` = `msg+32`(qword) · `reconnect` = `+41`(u8) · 三 bool = `+44/+52/+60`(u8)
  （getter 伪代码 `reports/k73/pseudo/Auto__get_186E109E0.c` / `reports/k74/pseudo/Auto__get_186E10640.c` 等）。
  旧路线 `scanmem` 事后扫对象已 rejected → 本脚本用 `hookcb` 在**入口**取 `rdx` 快照。
- `Check(102)` = `TDGameTable.QueryBool(WATER_MASK_IS_MASK_OPEN, true)`，实读 false；
  `DealGameEnter` L167 只有它为真才调 `sub_185FBF0A0`（进场景）。`force102` 只拦 `ConstType==102`。

实验设计（同进程内 A/B，客户端到 gate 后每 1–3 min 整链重试一次 → 一轮可看两遍）
  pass1：hook 装好、force102 = 0 → 读到 reconnect/三 bool，并拿到 102 的**真实返回值**
  pass2：force102 = 1 → 下一次 5001 → 看是否出现场景段

用法
  py-run workspace:azupro/raw/azupro/run/k80_probe.py --gate D:/Mau/WorkSpace/azupro/raw/azupro/run/gate_k80.jsonl [--tag k80]
        [--timeout 300] [--no-force] [--click 22]
判据（写进 jsonl，人工结论另落 F 记录）
  pass1.hits ≥ 1 · pass1.reconnect/b44/b52/b60 有值 · pass1.qb_last102 = 0（自然值）
  pass2.qb_forced ≥ 1 · pass2 之后 MJLog 出现 LoadingCoroutine/EnterGameFlow（或给出为什么没有）
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.request

AGENT = "http://127.0.0.1:18781"
HELPER = "http://127.0.0.1:18780/"
LOG_DIR = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\PersistentDataPath\Log"

SCENE_MARKERS = ["LoadingCoroutine", "EnterGameFlow", "EnterWorld", "OnPlayerMgrReady"]
GATE_MARKERS = ["DealGameEnter", "InitGame", "WATER_MASK_IS_MASK_OPEN", "SkillService", "NullReferenceException"]
TAIL_MARKERS = ["pagePlatformLogin", "pageNetCommonTip", "force_upgrade"]


def now():
    return time.strftime("%H:%M:%S")


class Rec(object):
    def __init__(self, path):
        self.path = path
        self.t0 = time.time()

    def __call__(self, **kw):
        kw["t"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        kw["el"] = round(time.time() - self.t0, 1)
        line = json.dumps(kw, ensure_ascii=False)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(line + "\n")
        print(line)
        return kw


def agent_cmd(obj, timeout=20.0):
    data = json.dumps(obj).encode()
    req = urllib.request.Request(AGENT + "/cmd", data=data,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read().decode("utf-8", "replace")
    try:
        return json.loads(raw)
    except Exception:
        return {"ok": True, "raw": raw[:400]}


def helper_cmd(obj, timeout=10.0):
    data = json.dumps(obj).encode()
    req = urllib.request.Request(HELPER, data=data,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def agent_root(timeout=3.0):
    with urllib.request.urlopen(AGENT + "/", timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def wait_agent(rec, tmo=90):
    t_end = time.time() + tmo
    while time.time() < t_end:
        try:
            j = agent_root()
            if j.get("game_assembly") and "AZUPRO_JP" in (j.get("module") or ""):
                rec(ev="agent_up", pid=j.get("pid"), uptime=j.get("uptime_ms"), ga=j.get("game_assembly"))
                return j
            rec(ev="agent_foreign", pid=j.get("pid"), module=j.get("module"))
        except Exception:
            pass
        time.sleep(1.5)
    rec(ev="agent_timeout")
    return None


def gate_events(path):
    out = []
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            for ln in f:
                try:
                    out.append(json.loads(ln))
                except Exception:
                    continue
    except OSError:
        pass
    return out


def wait_frames(rec, path, since, tmo, nth=1):
    """等 since 之后第 nth 次 tcp_ack_sent frames=4。返回该事件或 None。"""
    t_end = time.time() + tmo
    seen = 0
    while time.time() < t_end:
        n = 0
        hit = None
        for j in gate_events(path):
            if j.get("ev") != "tcp_ack_sent" or j.get("frames") != 4:
                continue
            if since and str(j.get("t", "")).split("T")[-1] < since:
                continue
            n += 1
            if n == nth:
                hit = j
                break
        seen = max(seen, n)
        if hit:
            rec(ev="frames4", nth=nth, t=hit.get("t"), peer=hit.get("peer"), ab=hit.get("ab"))
            return hit
        time.sleep(1.5)
    rec(ev="frames4_timeout", nth=nth, seen=seen)
    return None


def newest_log():
    best = None
    try:
        for name in os.listdir(LOG_DIR):
            if not name.startswith("MJLog_"):
                continue
            p = os.path.join(LOG_DIR, name)
            m = os.path.getmtime(p)
            if best is None or m > best[0]:
                best = (m, p)
    except OSError:
        pass
    return best[1] if best else None


def scan_log(path, tmo_kb=400):
    """扫 MJLog：场景段 / 闸段 / 尾部标记各自计数。"""
    if not path or not os.path.exists(path):
        return {"log": None}
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            txt = f.read()
    except OSError:
        return {"log": path, "err": "read_failed"}
    res = {"log": os.path.basename(path), "bytes": len(txt.encode("utf-8", "replace")),
           "lines": txt.count("\n")}
    for group, names in (("scene", SCENE_MARKERS), ("gate", GATE_MARKERS), ("tail", TAIL_MARKERS)):
        for m in names:
            res[group + "." + m] = len(re.findall(re.escape(m), txt))
    # 首末时间戳
    ts = re.findall(r"\[(\d\d:\d\d:\d\d\.\d+)\]", txt)
    if ts:
        res["first_ts"] = ts[0]
        res["last_ts"] = ts[-1]
    return res


def sample(rec, tag):
    st = {}
    try:
        st["hookstate"] = agent_cmd({"cmd": "hookstate"})
    except Exception as e:
        st["hookstate"] = {"err": str(e)}
    try:
        st["qbstat"] = agent_cmd({"cmd": "qbstat"})
    except Exception as e:
        st["qbstat"] = {"err": str(e)}
    try:
        st["scene"] = agent_cmd({"cmd": "scene"})
    except Exception as e:
        st["scene"] = {"err": str(e)}
    log = newest_log()
    st["log"] = scan_log(log)
    rec(ev="sample", tag=tag, **st)
    return st


def main(argv):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--gate", required=True)
    ap.add_argument("--out", default=r"D:\Mau\WorkSpace\azupro\raw\azupro\run\k80_probe.jsonl")
    ap.add_argument("--tag", default="k80")
    ap.add_argument("--timeout", type=int, default=300)
    ap.add_argument("--click", type=float, default=22.0)
    ap.add_argument("--no-force", action="store_true")
    ap.add_argument("--since", default="")
    a = ap.parse_args(argv[1:])

    rec = Rec(a.out)
    rec(ev="start", tag=a.tag, gate=a.gate, force=not a.no_force)

    if not wait_agent(rec):
        return 4

    # 1) 装两个 hook（force102 先关——要先看自然值）
    rec(ev="hookcb", r=agent_cmd({"cmd": "hookcb"}))
    rec(ev="hookscene", r=agent_cmd({"cmd": "hookscene"}))
    rec(ev="force102", r=agent_cmd({"cmd": "force102", "on": "0"}))
    rec(ev="qbstat", r=agent_cmd({"cmd": "qbstat"}))

    # 2) 置前（Unity 后台不推进登录链：判据 k78 / 判例 background-window-stalls-login-chain）
    left = a.click - (time.time() - rec.t0)
    if left > 0:
        time.sleep(left)
    try:
        rec(ev="click", r=helper_cmd({"cmd": "click", "x": 100, "y": 100}))
        rec(ev="activate", r=helper_cmd({"cmd": "activate"}))
    except Exception as e:
        rec(ev="helper_err", err=str(e))

    # 3) pass1：等第一轮四帧 → 采样（自然 Check(102)）
    since = a.since or time.strftime("%H:%M:%S")
    if not wait_frames(rec, a.gate, a.since, min(120, a.timeout)):
        sample(rec, "pass1_timeout")
        return 1
    time.sleep(2.0)
    p1 = sample(rec, "pass1")

    if a.no_force:
        rec(ev="done", mode="no_force")
        return 0

    # 4) 开 force102 → 等下一轮四帧 → 采样（是否进场景）
    rec(ev="force102_on", r=agent_cmd({"cmd": "force102", "on": "1"}))
    left = a.timeout - (time.time() - rec.t0)
    if left < 30:
        left = 30
    wait_frames(rec, a.gate, since, int(left), nth=2)
    time.sleep(4.0)
    p2 = sample(rec, "pass2")
    time.sleep(20.0)
    p3 = sample(rec, "pass3")

    # 5) 判据摘要（只陈述事实，不下「进场景」以外的结论）
    hs1 = p1.get("hookstate") or {}
    qb1 = p1.get("qbstat") or {}
    qb3 = p3.get("qbstat") or {}
    l3 = p3.get("log") or {}
    rec(ev="verdict",
        pass1_hits=hs1.get("hits"), pass1_result=hs1.get("result"),
        reconnect=hs1.get("reconnect"), b44=hs1.get("b44"), b52=hs1.get("b52"), b60=hs1.get("b60"),
        pass1_natural_102=qb1.get("last102"), forced=qb3.get("forced"), n102=qb3.get("n102"),
        scene1=(p1.get("scene") or {}).get("hits"), scene2=(p2.get("scene") or {}).get("hits"),
        scene3=(p3.get("scene") or {}).get("hits"),
        scene_marks={k: v for k, v in l3.items() if k.startswith("scene.")})
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
