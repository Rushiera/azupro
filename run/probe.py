# -*- coding: utf-8 -*-
"""统一探针骨架（todo #68 ②③）：阶段机 + 动作列表——一轮实验可验多个假设。

为什么重写：`k63_*`→`k65e_probe` 共 12 个同构脚本，每个 300+ 行、每轮复制一份、判据各写一遍，
上一版的错误判据会跟着复制下去（v5 的假 0 就是这么传了三个文件）。这里只保留一条链：
  等 agent → 等引擎 → 等轮次 → 动作…→ 收口
动作用命令行声明，所以「一轮多假设」= 一串动作，不用改代码。

用法
  py-run workspace:azupro/raw/azupro/run/probe.py --tag k68 --actions "wait_agent,selftest"
  py-run workspace:azupro/raw/azupro/run/probe.py --tag k68w --actions "wait_engine,stats,wait_round,instance,kcp,poke:k48,sleep:3,stats,judge:rxPkts>=1"

动作（逗号分隔；参数用 ':' 追加）
  wait_agent[:秒]     等 18781 就绪（默认 420）
  wait_engine[:秒]    等新 MJLog（创建时刻 > 启动时刻）出现 pagePlatformLogin
  wait_round[:秒]     等 gate 日志首条 `udp conv=1 cmd=81`（KCP 轮开始）
  stats               读 udpstats 快照
  selftest            调 agent `selftest`（口径自检；判据见 G-观测面 §二）
  instance            扫 KcpSocket 活实例（对象头 + m_Kcp 两段过滤）
  kcp[:N]             读 Kcp 字段 N 次（默认 1，间隔 0.25 s）
  poke[:tag]          写 gate_poke.json 触发 48 B KCP 探针（等 0.5 s）
  log[:N]             抓客户端日志新增 N 行（默认 20）
  sleep:秒
  judge:<expr>        对最终 udpstats 求值（例 `rxPkts>=1`），写 verdict

输出：run/<tag>_probe.jsonl —— 事件名与 `round.py report` 兼容
      （start/s/agent_up/platform_login/udp_first/latch/sample/stats_final/gate_side/verdict/done/fail）
"""
import json
import os
import sys
import time
import urllib.request

AGENT = "http://127.0.0.1:18781"
RUN = os.path.dirname(os.path.abspath(__file__))
POKE = os.path.join(RUN, "gate_poke.json")
CLIENT_DIR = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\PersistentDataPath\Log"

POKE_KCP = ("0000000000000000" "01000000" "51" "00" "0100" "00200000"
            "00000000" "00000000" "10000000" "4142434445464748494a4b4c4d4e4f50")

STAT_KEYS = ("rxPkts", "rxBytes", "rx48", "rx57", "rx83", "rx189", "rx32", "rx33",
             "rx36", "rxOther", "tcpPkts", "rxUnknown", "rxEagain", "rxPending",
             "rxErrOther", "rxFromNull", "rxLastLen", "udp", "cand", "calls")

T0 = time.time()
OUT = None
F = None


# ---------- 基础 ----------

def rec(ev, **kw):
    o = {"ev": ev, "t": round(time.time() - T0, 3), "wall": time.strftime("%H:%M:%S")}
    o.update(kw)
    F.write(json.dumps(o, ensure_ascii=False) + "\n")
    F.flush()


def post_json(obj, timeout=5.0):
    data = json.dumps(obj).encode("utf-8")
    req = urllib.request.Request(AGENT + "/cmd", data=data,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read().decode("utf-8", "replace")
    try:
        return json.loads(body)
    except Exception:
        return {"ok": False, "raw": body[:200]}


def get_root(timeout=2.0):
    with urllib.request.urlopen(AGENT + "/", timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def stats():
    try:
        return post_json({"cmd": "udpstats"}, timeout=4.0)
    except Exception as e:
        return {"err": str(e)}


def pick_stats(s):
    return {k: s.get(k) for k in STAT_KEYS if s.get(k) is not None}


def peek(addr, n):
    try:
        return post_json({"cmd": "peek", "addr": hex(addr), "len": str(n)}).get("hex", "")
    except Exception:
        return ""


def u32le(hexs):
    try:
        b = bytes.fromhex(hexs)
        return int.from_bytes(b[0:4], "little") if len(b) >= 4 else None
    except Exception:
        return None


def qword(hexs):
    try:
        b = bytes.fromhex(hexs)
        return int.from_bytes(b[0:8], "little") if len(b) >= 8 else None
    except Exception:
        return None


def new_log(not_before):
    """只认创建时刻晚于探针启动的 MJLog（判例：stale-mjlog-as-ready-signal）。"""
    best = None
    try:
        for n in os.listdir(CLIENT_DIR):
            if not n.startswith("MJLog_"):
                continue
            p = os.path.join(CLIENT_DIR, n)
            c = os.path.getctime(p)
            if c > not_before and (best is None or c > best[0]):
                best = (c, p)
    except Exception:
        return None
    return best[1] if best else None


def log_tail(path, off):
    try:
        with open(path, "rb") as f:
            f.seek(off)
            b = f.read()
        return b.decode("utf-8", "replace"), off + len(b)
    except Exception:
        return "", off


# ---------- 动作 ----------

class Ctx:
    def __init__(self):
        self.gate_log = None
        self.gate_off = 0
        self.log_path = None
        self.log_off = 0
        self.ks = None
        self.kcp = None
        self.peer = None
        self.last_stats = {}


def a_wait_agent(c, arg):
    dl = time.time() + float(arg or 420)
    while time.time() < dl:
        try:
            info = get_root(1.5)
            rec("agent_up", pid=info.get("pid"), ga=info.get("game_assembly"))
            return True
        except Exception:
            time.sleep(0.5)
    rec("fail", why="agent_not_up")
    return False


def a_wait_engine(c, arg):
    dl = time.time() + float(arg or 420)
    while time.time() < dl:
        p = new_log(T0)
        if p:
            txt = ""
            try:
                with open(p, "r", encoding="utf-8", errors="replace") as f:
                    txt = f.read()
            except Exception:
                pass
            if "pagePlatformLogin" in txt:
                c.log_path = p
                c.log_off = 0
                rec("platform_login", path=p, size=len(txt))
                return True
        time.sleep(1.0)
    rec("fail", why="platform_login_timeout")
    return False


def a_wait_round(c, arg):
    dl = time.time() + float(arg or 420)
    hb = 0.0
    while time.time() < dl:
        if c.gate_log and os.path.exists(c.gate_log):
            txt, _ = log_tail(c.gate_log, c.gate_off)
            for line in txt.splitlines():
                if '"ev": "udp"' in line and '"cmd": 81' in line:
                    try:
                        o = json.loads(line)
                    except Exception:
                        continue
                    c.peer = o.get("peer")
                    if c.peer:
                        rec("udp_first", peer=c.peer, t_gate=o.get("t"), n=o.get("n"))
                        return True
        if time.time() - hb > 20:
            hb = time.time()
            rec("waiting_round")
        time.sleep(0.1)
    rec("fail", why="no_udp_round")
    return False


def a_stats(c, arg):
    s = stats()
    c.last_stats = s
    rec("s", **pick_stats(s))
    return True


def a_selftest(c, arg):
    try:
        o = post_json({"cmd": "selftest"}, timeout=20.0)
    except Exception as e:
        rec("selftest", ok=False, err=str(e))
        return True
    rec("selftest", **{k: v for k, v in o.items() if k != "ev"})
    return True


def a_instance(c, arg):
    try:
        items = post_json({"cmd": "scan", "keyword": "KcpSocket"}, timeout=60.0).get("items", [])
    except Exception as e:
        rec("fail", why="scan_error", err=str(e))
        return True
    for it in items:
        if it.get("cls") == "Lens.Framework.Managers.KcpSocket":
            c.ks = it["ptr"]
    if not c.ks:
        rec("fail", why="klass_missing")
        return True
    try:
        sm = post_json({"cmd": "scanmem", "klass": c.ks, "limit": 4096, "maxmb": 3072}, timeout=30.0)
    except Exception as e:
        rec("fail", why="scanmem_error", err=str(e))
        return True
    hits = sm.get("hits") or []
    rec("scanmem", count=sm.get("count"), shown=len(hits))
    hits = sorted(hits, key=lambda h: int(h, 16), reverse=True)
    want = int(c.ks, 16)
    try:
        kc = post_json({"cmd": "scan", "keyword": "kcp2k.Kcp"}, timeout=60.0).get("items", [])
    except Exception:
        kc = []
    kcls = None
    for it in kc:
        if it.get("cls") == "kcp2k.Kcp":
            kcls = int(it["ptr"], 16)
    if not kcls:
        rec("fail", why="kcp_klass_missing")
        return True
    for h in hits[:24]:
        a = int(h, 16)
        if qword(peek(a, 8)) != want:
            continue
        m = qword(peek(a + 0x138, 8))
        if not m:
            continue
        if qword(peek(m, 8)) == kcls:
            c.kcp = hex(m)
            rec("latch", addr=h, socket=None, kcp=c.kcp, off_f0=peek(a + 0xF0, 8),
                off_140=peek(a + 0x140, 4))
            return True
    rec("fail", why="instance_missing", hits=len(hits))
    return True


def a_kcp(c, arg):
    n = int(arg or 1)
    for i in range(n):
        o = {"i": i}
        if c.kcp:
            for fld in ("rcv_nxt", "snd_una", "snd_nxt"):
                try:
                    o[fld] = post_json({"cmd": "getfield", "ns": "kcp2k", "name": "Kcp",
                                        "field": fld, "obj": c.kcp}).get("value")
                except Exception:
                    o[fld] = None
        s = stats()
        o.update({k: s.get(k) for k in ("rxPkts", "rxBytes", "tcpPkts", "rxLastLen")})
        rec("sample", **o)
        if i + 1 < n:
            time.sleep(0.25)
    return True


def a_poke(c, arg):
    if not c.peer:
        rec("poke_skip", why="no_peer")
        return True
    port = int(c.peer.split(":")[-1])
    obj = {"tag": arg or "probe-k48", "host": "127.0.0.1", "port": port,
           "hex": POKE_KCP, "count": 1, "interval_ms": 0}
    with open(POKE, "w", encoding="utf-8") as f:
        json.dump(obj, f)
    rec("poke_kcp", port=port, tag=obj["tag"])
    time.sleep(0.5)
    return True


def a_log(c, arg):
    n = int(arg or 20)
    if not c.log_path:
        rec("log_skip", why="no_log")
        return True
    txt, c.log_off = log_tail(c.log_path, c.log_off)
    lines = [x for x in txt.splitlines() if x.strip()]
    tail = lines[-n:]
    rec("client_log", lines=len(lines), tail=tail)
    return True


def a_sleep(c, arg):
    time.sleep(float(arg or 1))
    return True


def a_judge(c, arg):
    s = c.last_stats or {}
    expr = (arg or "").strip()
    ok = None
    try:
        left, right = expr.split(">=")
        ok = (s.get(left.strip()) or 0) >= int(right.strip())
    except Exception:
        try:
            left, right = expr.split("==")
            ok = (s.get(left.strip()) or 0) == int(right.strip())
        except Exception:
            ok = None
    rec("verdict", expr=expr, ok=ok, stats=pick_stats(s),
        note="judge 为单条判据；结论另需第二条腿（客户端日志 / 对端回执）")
    return True


ACTIONS = {
    "wait_agent": a_wait_agent,
    "wait_engine": a_wait_engine,
    "wait_round": a_wait_round,
    "stats": a_stats,
    "selftest": a_selftest,
    "instance": a_instance,
    "kcp": a_kcp,
    "poke": a_poke,
    "log": a_log,
    "sleep": a_sleep,
    "judge": a_judge,
}


def main(argv):
    global OUT, F
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    # py-run 的 args 原样传入，首尾引号不会被 shell 剥离 → 这里统一去掉
    argv = [a.strip('"').strip("'") if isinstance(a, str) else a for a in argv]

    tag = "probe"
    actions = ""
    gate_log = None
    i = 1
    while i < len(argv):
        a = argv[i]
        if a == "--tag" and i + 1 < len(argv):
            tag = argv[i + 1]
            i += 2
        elif a == "--actions" and i + 1 < len(argv):
            actions = argv[i + 1]
            i += 2
        elif a == "--gate-log" and i + 1 < len(argv):
            gate_log = argv[i + 1]
            i += 2
        else:
            i += 1

    if not actions:
        print(__doc__)
        return 1

    OUT = os.path.join(RUN, "%s_probe.jsonl" % tag)
    F = open(OUT, "a", encoding="utf-8")
    c = Ctx()
    try:
        c.gate_log = gate_log or latest_gate()
        c.gate_off = os.path.getsize(c.gate_log) if c.gate_log and os.path.exists(c.gate_log) else 0
        rec("start", tag=tag, actions=actions, gate_log=c.gate_log, gate_off=c.gate_off)

        for item in actions.split(","):
            item = item.strip()
            if not item:
                continue
            name, _, arg = item.partition(":")
            fn = ACTIONS.get(name)
            if not fn:
                rec("fail", why="unknown_action", action=name)
                return 2
            rec("act", name=name, arg=arg)
            t = time.time()
            keep = fn(c, arg)
            rec("act_done", name=name, ms=int((time.time() - t) * 1000))
            if keep is False:
                rec("done", aborted=True)
                return 1
        rec("done", aborted=False)
        return 0
    finally:
        F.close()
        print("out=%s" % OUT)


def latest_gate():
    best = None
    try:
        for n in os.listdir(RUN):
            if n.startswith("gate_") and n.endswith(".jsonl"):
                p = os.path.join(RUN, n)
                m = os.path.getmtime(p)
                if best is None or m > best[0]:
                    best = (m, p)
    except Exception:
        return None
    return best[1] if best else None


if __name__ == "__main__":
    sys.exit(main(sys.argv))
