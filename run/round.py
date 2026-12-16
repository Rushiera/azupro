# -*- coding: utf-8 -*-
"""azupro 实验轮现场检查与轮次占用（判据台账 → ccbp:L3/azupro/G-观测面.md §六）。

子命令
  status      现场一屏：锁 / 游戏进程 / agent / 32001 归属 / 部署哈希 / d3d9 / 最新 MJLog / gate 日志末事件
  preflight   起游戏前六项检查，任一项 BLOCK → 退出码 1（不要起游戏）
              `--candidate <ver>`：候选轮通道（部署件 == agent/dwmapi_mods_<ver>.dll 时给 WARN 不 BLOCK）
              前置 = 该候选已过 `selftest_host --ver <ver>` 8/8；收工必须写判定（过 → 换指针 / 不过 → 回滚）
  claim       占轮（写 run/round_lock.json）；同轮重复 claim 幂等
  release     释放
  report      把探针 jsonl 收敛成「每轮一行」

用法
  py-run workspace:azupro/raw/azupro/run/round.py status
  py-run workspace:azupro/raw/azupro/run/round.py claim --purpose "1001 body type"
  py-run workspace:azupro/raw/azupro/run/round.py preflight
  py-run workspace:azupro/raw/azupro/run/round.py report run/k65e_probe.jsonl
  py-run workspace:azupro/raw/azupro/run/round.py release

为什么存在：54 条推理现场里至少 9 条是观测面自身出错（假 0 / 口径漂移 / 产物误认 /
并行会话抢绑 32001）。起游戏一次 ~60 s、KCP 窗口只有 5 s、每进程只一轮——一次被污染的
轮次等于整轮白跑。本工具把「起之前该确认什么」写成可跑的检查，不靠记性。
"""
import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.request

RUN = os.path.dirname(os.path.abspath(__file__))
GAME = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP"
LOG_DIR = os.path.join(GAME, "PersistentDataPath", "Log")
AGENT = "http://127.0.0.1:18781"
LOCK = os.path.join(RUN, "round_lock.json")
AGENT_DIR = os.path.join(os.path.dirname(RUN), "agent")
AGENT_DLL = os.path.join(AGENT_DIR, "dwmapi_mods_v7.dll")
KNOWN_GOOD = os.path.join(RUN, "known_good.json")
PORT = 32001
LOCK_TTL = 45 * 60


# ---------- 基础 ----------

def sh(args, timeout=20):
    try:
        p = subprocess.run(args, capture_output=True, timeout=timeout)
        out = p.stdout.decode("gbk", "replace")
        if not out.strip():
            out = p.stdout.decode("utf-8", "replace")
        return out
    except Exception as e:
        return "ERR:%s" % e


def ps_json(script, timeout=25):
    """跑一段 PowerShell，把结果按 JSON 解析（失败返回 None）。"""
    txt = sh(["powershell", "-NoProfile", "-Command", script], timeout=timeout).strip()
    if not txt or txt.startswith("ERR:"):
        return None
    try:
        return json.loads(txt)
    except Exception:
        return None


def sha256(path):
    try:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for b in iter(lambda: f.read(1 << 20), b""):
                h.update(b)
        return h.hexdigest().upper(), os.path.getsize(path)
    except Exception:
        return None, None


def latest_agent_dll():
    """agent/ 下 mtime 最新的 dwmapi_mods_v*.dll —— 只作「有非白名单产物」的提示，**不作期望值**。

    2026-12-03 判据缺陷：把「mtime 最新」当期望版本，于是 v11 一编译出来 `status` 就把
    实测稳定的 v7 判成「不可」。期望版本现在只认 `run/known_good.json`（见 known_good）。
    """
    best = None
    try:
        for n in os.listdir(AGENT_DIR):
            if n.startswith("dwmapi_mods_v") and n.endswith(".dll"):
                p = os.path.join(AGENT_DIR, n)
                m = os.path.getmtime(p)
                if best is None or m > best[0]:
                    best = (m, p)
    except Exception:
        return None
    return best[1] if best else None


def known_good():
    """期望部署版本 = run/known_good.json 指针（sha256 + why + pointer）。

    为什么不取 mtime 最新：新编出来的件未必上过机。2026-12-03 v8–v11 连崩三局，而 v7 稳定；
    「部署是不是本轮该用的那版」只能由一份显式台账回答，文件时间回答不了。
    """
    try:
        with open(KNOWN_GOOD, "r", encoding="utf-8") as f:
            o = json.load(f)
        rel = (o.get("pointer") or "").replace("/", os.sep)
        p = os.path.join(os.path.dirname(RUN), rel) if rel else None
        return {
            "path": p,
            "sha": (o.get("sha256") or "").upper(),
            "bytes": o.get("bytes"),
            "name": os.path.basename(p) if p else "?",
            "why": o.get("why", ""),
            "fallback": False,
        }
    except Exception as e:
        return {
            "path": AGENT_DLL,
            "sha": None,
            "bytes": None,
            "name": os.path.basename(AGENT_DLL),
            "why": "known_good.json 不可读（%s）→ 回落 v7" % e,
            "fallback": True,
        }


def other_agent_dlls(keep_name):
    """agent/ 下除 known_good 外的 dwmapi_mods_v*.dll —— 只提示「存在未上机产物」。"""
    out = []
    try:
        for n in sorted(os.listdir(AGENT_DIR)):
            if n.startswith("dwmapi_mods_v") and n.endswith(".dll") and n != keep_name:
                p = os.path.join(AGENT_DIR, n)
                out.append((os.path.getmtime(p), n))
    except Exception:
        return []
    out.sort(reverse=True)
    return [n for _, n in out]


def now_s():
    return time.strftime("%Y-%m-%d %H:%M:%S")


# ---------- 现场读取 ----------

def port_owners(port=PORT):
    """返回 [(proto, pid)]——UDP/TCP 上占用该端口的进程。"""
    txt = sh(["netstat", "-ano", "-p", "UDP"]) + sh(["netstat", "-ano", "-p", "TCP"])
    out = []
    for line in txt.splitlines():
        parts = line.split()
        if len(parts) < 4:
            continue
        if parts[0] not in ("UDP", "TCP"):
            continue
        if not parts[1].endswith(":%d" % port):
            continue
        pid = parts[-1]
        if pid.isdigit() and int(pid) > 0:
            out.append((parts[0], int(pid)))
    return out


def owner_is_new_chain(cmdline):
    """32001 上的「新主仓常驻」判定（2026-12-16 起）＝ LurukaPS node `src\\main.js` + `udp_sink.py`。

    新架构下 32001 常驻被占（bat 起）；这两种占用是预期，不构成 BLOCK。
    其它占用者（旧 gate / 未知进程）才是「被占」。
    """
    c = (cmdline or "").lower()
    return ("src\\main.js" in c) or ("src/main.js" in c) or ("udp_sink.py" in c)


def proc_cmd(pid):
    obj = ps_json('$p=Get-CimInstance Win32_Process -Filter "ProcessId=%d"; '
                  'ConvertTo-Json @{cmd=$p.CommandLine; name=$p.Name} -Compress' % pid)
    if not obj:
        return None, None
    return obj.get("name"), obj.get("cmd")


def game_procs():
    obj = ps_json('$p=Get-CimInstance Win32_Process -Filter "Name=\'AzurPromiliaJP.exe\'"; '
                  'ConvertTo-Json @($p | ForEach-Object { @{pid=$_.ProcessId; '
                  'start=$_.CreationDate.ToString("HH:mm:ss")} }) -Compress')
    if not obj:
        return []
    if isinstance(obj, dict):
        obj = [obj]
    return obj


def agent_alive():
    for cmd in ('{"cmd":"ping"}',):
        try:
            req = urllib.request.Request(AGENT + "/cmd", data=cmd.encode(),
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=3) as r:
                body = r.read().decode("utf-8", "replace")
            try:
                return True, json.loads(body)
            except Exception:
                return True, {"raw": body[:120]}
        except Exception as e:
            return False, {"err": str(e)}


def latest_logs(n=3):
    try:
        items = []
        for name in os.listdir(LOG_DIR):
            if not name.startswith("MJLog_"):
                continue
            p = os.path.join(LOG_DIR, name)
            items.append((os.path.getmtime(p), os.path.getctime(p), name,
                          os.path.getsize(p)))
        items.sort(reverse=True)
        return items[:n]
    except Exception:
        return []


def latest_gate_log():
    best = None
    for name in os.listdir(RUN):
        if not (name.startswith("gate_") and name.endswith(".jsonl")):
            continue
        p = os.path.join(RUN, name)
        m = os.path.getmtime(p)
        if best is None or m > best[0]:
            best = (m, p)
    if not best:
        return None, None
    last = None
    try:
        with open(best[1], "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip()
                if line:
                    last = line
    except Exception:
        pass
    ev = None
    if last:
        try:
            o = json.loads(last)
            ev = "%s @%s" % (o.get("ev"), o.get("t") or o.get("wall") or "")
        except Exception:
            ev = last[:100]
    return best[1], ev


def read_lock():
    try:
        with open(LOCK, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def write_lock(obj):
    with open(LOCK, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


def pid_alive(pid):
    return bool(ps_json('Get-Process -Id %d -ErrorAction SilentlyContinue | '
                        'ConvertTo-Json @{pid=$_.Id} -Compress' % pid))


def lock_state():
    o = read_lock()
    if not o:
        return None
    age = time.time() - float(o.get("ts", 0))
    if age > LOCK_TTL:
        return {"obj": o, "age": age, "stale": True, "alive": pid_alive(o.get("pid", 0))}
    return {"obj": o, "age": age, "stale": False, "alive": pid_alive(o.get("pid", 0))}


# ---------- 子命令 ----------

def aux_liveness(game_running=False):
    """辅助常驻件存活（2026-12-14 新开：采集器丢 2 天、存档守护三次静默死亡各 10–20 h）。

    判据：采集器 = `run/logprobe/mjlog_err.jsonl` 的 mtime 年龄（游戏在跑且 >600 s 判停摆；游戏没跑时它本就闲着）；
    守护 = `backups/heartbeat.json` 的 epoch 年龄（游戏在跑且 >900 s 判停摆）。
    只报不拦——停摆不该阻止起游戏，但必须一屏可见。
    """
    out = []
    now = time.time()
    p = os.path.join(RUN, "logprobe", "mjlog_err.jsonl")
    age = int(now - os.path.getmtime(p)) if os.path.exists(p) else None
    out.append(("采集器 watch_mjlog", age, bool(game_running) and (age is None or age > 600)))
    hb = os.path.join(os.path.dirname(RUN), "backups", "heartbeat.json")
    age2 = None
    running = False
    try:
        with open(hb, encoding="utf-8") as f:
            rec = json.load(f)
        age2 = int(now - int(rec.get("epoch") or 0))
        running = bool(rec.get("game_running"))
    except Exception:
        pass
    out.append(("存档守护 azur_backup", age2, age2 is None or (running and age2 > 900)))
    return out


def cmd_status():
    print("=== azupro 实验轮现场 · %s ===" % now_s())

    lk = lock_state()
    if not lk:
        print("锁      : 无")
    else:
        o = lk["obj"]
        flag = "STALE" if lk["stale"] else ("ALIVE" if lk["alive"] else "DEAD-PID")
        print("锁      : %s · owner=%s pid=%s · %s · 起于 %s（%.0f min 前）"
              % (flag, o.get("owner"), o.get("pid"), o.get("purpose", ""),
                 o.get("at", "?"), lk["age"] / 60))

    gp = game_procs()
    if not gp:
        print("游戏    : 无（可起）")
    else:
        print("游戏    : %s" % " · ".join("pid %s 起于 %s" % (g.get("pid"), g.get("start")) for g in gp))

    alive, info = agent_alive()
    if alive:
        print("agent   : 18781 活 pid=%s" % (info.get("pid") if isinstance(info, dict) else "?"))
    else:
        print("agent   : 18781 不在（未到注入阶段 / 进程未起）")

    owners = port_owners()
    owner_unexpected = []
    if not owners:
        print("32001   : 空闲")
    else:
        seen = set()
        for proto, pid in owners:
            if pid in seen:
                continue
            seen.add(pid)
            name, cmdline = proc_cmd(pid)
            if owner_is_new_chain(cmdline):
                tag = "（新主仓常驻·预期）"
            else:
                tag = "（⚠ 非预期占用）"
                owner_unexpected.append(pid)
            print("32001   : 被占 %s pid=%s %s %s"
                  % (proto, pid, (cmdline or name or "")[:90], tag))

    deployed = os.path.join(GAME, "dwmapi.dll")
    dh, ds = sha256(deployed) if os.path.exists(deployed) else (None, None)
    kg = known_good()
    kh, ksz = sha256(kg["path"]) if kg["path"] and os.path.exists(kg["path"]) else (None, None)
    if not dh:
        print("dwmapi  : 游戏根无部署")
    elif kh and dh == kh:
        print("dwmapi  : = known_good %s（%d B · %s）" % (kg["name"], ds, dh[:16]))
    else:
        print("dwmapi  : ⚠ 部署 %d B %s ≠ known_good %s（%s B %s）"
              % (ds or 0, (dh or "")[:16], kg["name"], ksz or 0, (kh or "")[:16]))
        print("          判据源 run/known_good.json：%s" % kg["why"][:70])
    others = other_agent_dlls(kg["name"])
    if others:
        print("          未上机产物 %d 个（不参与判据，最新 %s）" % (len(others), others[0]))

    d3 = os.path.join(GAME, "d3d9.dll")
    print("d3d9    : %s" % ("存在 → 壳会卡在 43 MB，先删" if os.path.exists(d3) else "不存在（正常）"))

    for m, c, name, size in latest_logs(3):
        print("MJLog   : %s · ctime %s · %.1f KB"
              % (name, time.strftime("%H:%M:%S", time.localtime(c)), size / 1024.0))

    gl, ev = latest_gate_log()
    if gl:
        print("gate 日志: %s · 末事件 %s" % (os.path.basename(gl), ev))

    for name, age, stale in aux_liveness(bool(gp)):
        age_s = "无心跳" if age is None else ("%ds 前" % age)
        print("辅助    : %s %s%s" % (name, age_s, " ⚠ 停摆" if stale else "（活）"))

    # 结论
    blocks = []
    if gp:
        blocks.append("游戏已在跑")
    if owner_unexpected:
        blocks.append("32001 被非预期进程占用（pid %s）" % ",".join(str(x) for x in owner_unexpected))
    if os.path.exists(d3):
        blocks.append("d3d9.dll 在游戏根")
    if dh and kh and dh != kh:
        blocks.append("部署 agent ≠ known_good")
    print("结论    : %s" % ("可以起游戏" if not blocks else "不可 → " + " / ".join(blocks)))
    return 0


def cmd_claim(purpose):
    lk = lock_state()
    if lk and not lk["stale"] and lk["alive"] and lk["obj"].get("pid") != os.getpid():
        print("ERR|ROUND_LOCKED|%s 持有（pid %s · %s · %.0f min 前）"
              % (lk["obj"].get("owner"), lk["obj"].get("pid"),
                 lk["obj"].get("purpose", ""), lk["age"] / 60))
        return 2
    obj = {"owner": os.environ.get("CAT_NAME") or ("pid%d" % os.getpid()),
           "pid": os.getpid(), "purpose": purpose, "ts": time.time(),
           "at": now_s(), "host": os.environ.get("COMPUTERNAME", "?")}
    write_lock(obj)
    print("OK|CLAIMED|%s · %s" % (obj["owner"], purpose))
    return 0


def cmd_release():
    lk = read_lock()
    if not lk:
        print("OK|NO_LOCK|无需释放")
        return 0
    if lk.get("pid") != os.getpid() and pid_alive(lk.get("pid", 0)):
        print("WARN|NOT_OWNER|锁属 %s pid %s，仍删除（确认对方已收工再删）"
              % (lk.get("owner"), lk.get("pid")))
    try:
        os.remove(LOCK)
    except Exception as e:
        print("ERR|%s" % e)
        return 1
    print("OK|RELEASED|%s" % lk.get("purpose", ""))
    return 0


def cmd_preflight(purpose, candidate=None):
    print("--- preflight（六项，任一 BLOCK 则不占轮、不起游戏）---")
    fails = []

    lk = lock_state()
    if lk and not lk["stale"] and lk["alive"] and lk["obj"].get("pid") != os.getpid():
        print("[BLOCK] 0 轮次未被他人占用 ← %s pid %s（%s）"
              % (lk["obj"].get("owner"), lk["obj"].get("pid"), lk["obj"].get("purpose", "")))
        fails.append("轮次已被占用")
    else:
        print("[PASS] 0 轮次空闲")

    gp = game_procs()
    ok = not gp
    print("[%s] 1 无残留游戏进程 %s" % ("PASS" if ok else "BLOCK",
                                       "" if ok else gp))
    if not ok:
        fails.append("游戏在跑")

    owners = port_owners()
    bad = []
    seen = set()
    for proto, pid in owners:
        if pid in seen:
            continue
        seen.add(pid)
        _, cmdline = proc_cmd(pid)
        if not owner_is_new_chain(cmdline):
            bad.append("%s pid=%s %s" % (proto, pid, (cmdline or "")[:80]))
    if not owners:
        msg = "空闲"
    elif not bad:
        msg = "新主仓常驻在位（%s）" % " · ".join("%s pid=%s" % (p, i) for p, i in owners)
    else:
        msg = "非预期占用: " + " / ".join(bad)
    ok = not bad
    print("[%s] 2 32001 %s" % ("PASS" if ok else "BLOCK", msg))
    if not ok:
        fails.append("32001 被非预期进程占用")

    d3 = os.path.join(GAME, "d3d9.dll")
    ok = not os.path.exists(d3)
    print("[%s] 3 游戏根无 d3d9.dll" % ("PASS" if ok else "BLOCK"))
    if not ok:
        fails.append("d3d9.dll 存在")

    dh, ds = sha256(os.path.join(GAME, "dwmapi.dll")) if os.path.exists(os.path.join(GAME, "dwmapi.dll")) else (None, None)
    kg = known_good()
    kh, ksz = sha256(kg["path"]) if kg["path"] and os.path.exists(kg["path"]) else (None, None)
    ok = bool(dh) and bool(kh) and dh == kh
    # 候选轮（todo #77 的真机 A/B）：部署件 == 候选产物时不算 BLOCK，只给 WARN——
    # 默认判据不变（只有 known_good 才 PASS）。走候选通道前必须先在 selftest_host 上过 8/8，
    # 收工时必须落一条判定：过 → 换 known_good 指针；不过 → 回滚 known_good 并写记录。
    cand_hit = False
    if candidate:
        cand_path = os.path.join(AGENT_DIR, "dwmapi_mods_%s.dll" % candidate)
        cand_sha = sha256(cand_path)[0] if os.path.exists(cand_path) else None
        cand_hit = bool(dh) and bool(cand_sha) and dh == cand_sha
    if ok:
        print("[PASS] 4 部署 agent = known_good %s（部署 %s / 指针 %s）"
              % (kg["name"], (dh or "未部署")[:16], (kh or "缺失")[:16]))
    elif cand_hit:
        print("[WARN] 4 候选轮：部署 = dwmapi_mods_%s.dll（%s），指针仍 %s —— A/B 通道，收工须写判定"
              % (candidate, dh[:16], kg["name"]))
    else:
        print("[BLOCK] 4 部署 agent = known_good %s（部署 %s / 指针 %s）"
              % (kg["name"], (dh or "未部署")[:16], (kh or "缺失")[:16]))
        fails.append("agent 未部署或 ≠ known_good（改 run/known_good.json 才换期望；A/B 用 --candidate <ver>）")

    logs = latest_logs(1)
    base = logs[0] if logs else (0, 0, "无", 0)
    print("[PASS] 5 日志基线 = %s（ctime %s）——探针只认创建时刻晚于此的 MJLog"
          % (base[2], time.strftime("%H:%M:%S", time.localtime(base[1])) if base[1] else "?"))

    # 6 共享可变输入指纹（不 BLOCK）——2026-12-05 两次轮次被污染的共同根因：
    # 另会话在跑同一实验时改了 run/worldmap_notify.hex，起 gate 的一方读到的不是自己以为的体。
    # 判据不是「别改」，而是「这一轮用的到底是哪一份」：把 hash/mtime 打在 preflight 上，
    # 再与 gate 日志 worldmap_sent.body 的 sha256 对一眼，就能确认没串。
    for _f in ("worldmap_notify.hex", "token_body.hex", "obf_key.hex"):
        _p = os.path.join(RUN, _f)
        if os.path.exists(_p):
            _h, _sz = sha256(_p)
            print("[INFO] 6 共享输入 %s = %d B · %s · mtime %s（gate 日志记的 body 应与之一致）"
                  % (_f, _sz or 0, (_h or "")[:16],
                     time.strftime("%H:%M:%S", time.localtime(os.path.getmtime(_p)))))
        else:
            print("[INFO] 6 共享输入 %s = 缺失（gate 将不发对应帧）" % _f)

    if fails:
        print("结论 : BLOCK → " + " / ".join(fails) + "（未占轮，现场未改）")
        return 1

    write_lock({"owner": os.environ.get("CAT_NAME") or ("pid%d" % os.getpid()),
                "pid": os.getpid(), "purpose": purpose or "preflight",
                "ts": time.time(), "at": now_s(), "candidate": candidate or None,
                "mjlog_baseline": {"name": base[2], "ctime": base[1], "size": base[3]}})
    print("结论 : OK → 已占轮，可以起游戏（收工前 round.py release）")
    return 0


def cmd_report(path):
    if not os.path.isabs(path):
        cand = os.path.join(RUN, path) if not path.startswith("run") else os.path.join(os.path.dirname(RUN), path)
        path = cand if os.path.exists(cand) else os.path.join(RUN, os.path.basename(path))
    if not os.path.exists(path):
        print("ERR|NOT_FOUND|%s" % path)
        return 1

    rounds, cur = [], None
    for line in open(path, "r", encoding="utf-8", errors="replace"):
        line = line.strip()
        if not line:
            continue
        try:
            o = json.loads(line)
        except Exception:
            continue
        ev = o.get("ev")
        if ev == "start":
            cur = {"start": o.get("wall") or o.get("t"), "samples": 0,
                   "rcv": [], "final": None, "gate": None, "verdict": None,
                   "fails": [], "klass": None, "latch": None}
            rounds.append(cur)
        if cur is None:
            continue
        if ev == "s":
            cur["samples"] += 1
        elif ev == "sample":
            cur["samples"] += 1
            if o.get("rcv_nxt") is not None:
                cur["rcv"].append(o.get("rcv_nxt"))
        elif ev == "stats_final":
            cur["final"] = {k: o.get(k) for k in ("rxPkts", "rxBytes", "tcpPkts", "rx48",
                                                  "rx83", "rxFromNull", "rxUnknown", "udp", "cand")}
        elif ev == "gate_side":
            cur["gate"] = {k: v for k, v in o.items() if k in
                           ("udp", "udp_peer", "ack_sent", "udp_login_reply", "poke_sent",
                            "tcp_data", "tcp_ack_sent", "key_derived", "cmd82")}
        elif ev == "verdict":
            cur["verdict"] = o
        elif ev == "fail":
            cur["fails"].append(o.get("why"))
        elif ev == "klass":
            cur["klass"] = o.get("kcp_socket")
        elif ev == "latch":
            cur["latch"] = {"socket": o.get("socket"), "kcp": o.get("kcp")}

    if not rounds:
        print("ERR|NO_ROUND|%s" % path)
        return 1

    for i, r in enumerate(rounds, 1):
        f = r["final"] or {}
        rcvs = r["rcv"]
        print("--- 轮 %d · %s ---" % (i, r["start"]))
        if r["fails"]:
            print("  失败    : %s" % ",".join(str(x) for x in r["fails"]))
        print("  采样    : %d 点 · klass=%s" % (r["samples"], r["klass"] or "-"))
        print("  客户端  : rxPkts=%s rxBytes=%s tcpPkts=%s rx48=%s rx83=%s rxFromNull=%s"
              % (f.get("rxPkts"), f.get("rxBytes"), f.get("tcpPkts"), f.get("rx48"),
                 f.get("rx83"), f.get("rxFromNull")))
        if r["gate"]:
            print("  闸侧    : %s" % json.dumps(r["gate"], ensure_ascii=False))
        if rcvs:
            print("  rcv_nxt : 首 %s / 末 %s（%d 次读数）"
                  % (rcvs[0], rcvs[-1], len(rcvs)))
        if r["verdict"]:
            v = {k: v for k, v in r["verdict"].items() if k not in ("ev", "t", "wall")}
            print("  判定    : %s" % json.dumps(v, ensure_ascii=False))
        # 口径自证
        rx, tcp = f.get("rxPkts") or 0, f.get("tcpPkts") or 0
        if tcp == 0:
            print("  自证    : ❌ tcpPkts=0 → 观测面未证明活着，任何「未到达」结论作废")
        elif rx == 0:
            print("  自证    : ⚠ 钩子活但 UDP 0 读——先查 gate 侧是否真发了（gate 段计数）")
        else:
            print("  自证    : ✅ 钩子活 + UDP 读到 ≥1（%d）" % rx)
    return 0


def cmd_wait(timeout):
    """等上一轮释放：游戏退出 + 32001 空闲。返回 0 = 已释放，1 = 超时。"""
    dl = time.time() + timeout
    last = ""
    while time.time() < dl:
        gp = game_procs()
        owners = port_owners()
        msg = "游戏 %s · 32001 %s" % (
            ("pid %s" % ",".join(str(g.get("pid")) for g in gp)) if gp else "无",
            ("被占 pid %s" % owners[0][1]) if owners else "空闲",
        )
        if msg != last:
            print("%s %s" % (time.strftime("%H:%M:%S"), msg))
            last = msg
        if not gp and not owners:
            print("OK|RELEASED|%s" % time.strftime("%H:%M:%S"))
            return 0
        time.sleep(2.0)
    print("TIMEOUT|STILL_BUSY|%s" % last)
    return 1


def main(argv):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    argv = [a.strip('"').strip("'") if isinstance(a, str) else a for a in argv]
    if len(argv) < 2:
        print(__doc__)
        return 1
    cmd = argv[1]
    rest = argv[2:]
    purpose = ""
    if "--purpose" in rest:
        i = rest.index("--purpose")
        if i + 1 < len(rest):
            purpose = rest[i + 1]
    if cmd == "status":
        return cmd_status()
    if cmd == "wait":
        t = 110
        if "--timeout" in rest:
            i = rest.index("--timeout")
            if i + 1 < len(rest):
                try:
                    t = int(rest[i + 1])
                except Exception:
                    pass
        return cmd_wait(t)
    if cmd == "claim":
        return cmd_claim(purpose or "未注明")
    if cmd == "release":
        return cmd_release()
    if cmd == "preflight":
        cand = None
        if "--candidate" in rest:
            i = rest.index("--candidate")
            if i + 1 < len(rest):
                cand = rest[i + 1]
        return cmd_preflight(purpose, cand)
    if cmd == "report":
        return cmd_report(rest[0] if rest else "")
    print("ERR|UNKNOWN_CMD|%s" % cmd)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
