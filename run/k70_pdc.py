# -*- coding: utf-8 -*-
"""k70_pdc：**不 invoke、不点击**，只靠客户端自身登录链（上工-9 实测：pagePlatformLogin 后自动走
UDP 1001 → TCP 5001 → 四帧），在 `tcp_ack_sent` 出现后立刻 scanmem 抓 `SCEnterGame` 实例，
读 L1 收窄出的四个闸字段（msg+41 / +44 / +52 / +60）与 data 指针（+32）。

为什么不用 k70_pd.py：它的触发器是 `invoke LoginManager.SdkLoginin`——已判「挂主线程 / 早退」
（判例 `2026-12-03_invoke-ui-entry-hangs-main-thread`），硬约束禁止。

判据（跑之前先写死，回执按这个读）：
  A 命中且可读     → `fields` 事件给出 reconnect/b44/b52/b60/data（十进制 + 原始 hex）
  B 扫到 0 命中    → `no_hit`（GC 已回收 / 5001 未到 / klass 取错），**不写「值 = 0」**
  C agent/gate/日志不可用 → `blocked` + 原因

用法
  py-run workspace:azupro/raw/azupro/run/k70_pdc.py --gate-log D:/Mau/WorkSpace/azupro/raw/azupro/run/gate_k73.jsonl
前置：gate 已在 32001 跑、游戏已起（agent 18781 随游戏起）、本脚本自己等页面与四帧。
"""
import json
import os
import sys
import time
import urllib.request

AGENT = "http://127.0.0.1:18781"
RUN = os.path.dirname(os.path.abspath(__file__))
CLIENT_DIR = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\PersistentDataPath\Log"
NS = "Protocal.Cs"
CLS = "SCEnterGame"

T0 = time.time()
OUT = None
GATE_LOG = os.path.join(RUN, "gate_k73.jsonl")
GATE_OFF = 0


def rec(ev, **kw):
    o = {"ev": ev, "t": round(time.time() - T0, 3), "wall": time.strftime("%H:%M:%S")}
    o.update(kw)
    OUT.write(json.dumps(o, ensure_ascii=False) + "\n")
    OUT.flush()


def post(obj, timeout=30.0):
    data = json.dumps(obj).encode("utf-8")
    req = urllib.request.Request(AGENT + "/cmd", data=data,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read().decode("utf-8", "replace")
    try:
        return json.loads(body)
    except Exception:
        return {"ok": False, "raw": body[:300]}


def get_root(timeout=2.0):
    with urllib.request.urlopen(AGENT + "/", timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def peek(addr, n):
    try:
        return post({"cmd": "peek", "addr": hex(addr), "len": str(n)}, timeout=10.0).get("hex", "")
    except Exception:
        return ""


def u64(hexs):
    try:
        b = bytes.fromhex(hexs)
        return int.from_bytes(b[:8], "little") if len(b) >= 8 else None
    except Exception:
        return None


def u8(hexs):
    try:
        b = bytes.fromhex(hexs)
        return b[0] if b else None
    except Exception:
        return None


def newest_log():
    best = None
    try:
        for n in os.listdir(CLIENT_DIR):
            if not n.startswith("MJLog_"):
                continue
            p = os.path.join(CLIENT_DIR, n)
            c = os.path.getctime(p)
            if best is None or c > best[0]:
                best = (c, p)
    except Exception:
        return None
    return best[1] if best else None


def log_has(path, needle):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return needle in f.read()
    except Exception:
        return False


def gate_new_events():
    """增量读 gate 日志（从上次 offset 起），返回新事件列表。"""
    global GATE_OFF
    out = []
    try:
        size = os.path.getsize(GATE_LOG)
    except OSError:
        return out
    if size < GATE_OFF:
        GATE_OFF = 0
    try:
        with open(GATE_LOG, "r", encoding="utf-8", errors="replace") as f:
            f.seek(GATE_OFF)
            txt = f.read()
            GATE_OFF = f.tell()
    except Exception:
        return out
    for line in txt.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except Exception:
            continue
    return out


def find_klass(keyword, want):
    try:
        items = post({"cmd": "scan", "keyword": keyword, "limit": 40}, timeout=90.0).get("items", [])
    except Exception as e:
        rec("fail", why="scan_error", err=str(e))
        return None, []
    hit = None
    for it in items:
        cls = it.get("cls") or it.get("name")
        if cls == want:
            hit = int(it["ptr"], 16)
    return hit, items


def log_hits(path):
    """客户端日志里与判据相关的行（证据第二条腿）。"""
    keys = ("DealGameEnter", "InitGame", "SkillService", "EnterGameCallback",
            "OnCsEnterGameReady", "EnterWorld")
    hits = {}
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            for i, line in enumerate(f, 1):
                for k in keys:
                    if k in line:
                        hits.setdefault(k, []).append(i)
    except Exception:
        pass
    return {k: {"n": len(v), "first": v[:3], "last": v[-2:]} for k, v in hits.items()}


def main(argv):
    global OUT, GATE_LOG
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    for i, a in enumerate(argv):
        if a == "--gate-log" and i + 1 < len(argv):
            GATE_LOG = os.path.abspath(argv[i + 1])
    tag = time.strftime("k73_%H%M%S")
    OUT = open(os.path.join(RUN, tag + ".jsonl"), "w", encoding="utf-8")
    rec("start", gate_log=GATE_LOG, mode="wait+scanmem（无 invoke / 无点击）")

    # 1) agent 就绪
    dl = time.time() + 240
    up = None
    while time.time() < dl:
        try:
            up = get_root(1.5)
            break
        except Exception:
            time.sleep(0.5)
    if not up:
        rec("fail", why="agent_not_up")
        return 3
    rec("agent_up", pid=up.get("pid"), ga=up.get("game_assembly"))

    # 2) 等客户端日志出现 pagePlatformLogin（客户端自己走到登录页）
    dl = time.time() + 300
    lg = None
    while time.time() < dl:
        p = newest_log()
        if p and log_has(p, "pagePlatformLogin"):
            lg = p
            break
        time.sleep(1.0)
    if not lg:
        rec("fail", why="platform_login_timeout")
        return 4
    rec("platform_login", path=lg, size=os.path.getsize(lg))

    # 3) 扫 klass（阶段矩阵：平台登录页之后才允许 scan）
    klass, items = find_klass(CLS, "%s.%s" % (NS, CLS))
    rec("klass_scan", keyword=CLS, count=len(items),
        klass=hex(klass) if klass else None,
        names=[(it.get("cls") or it.get("name")) for it in items[:12]])
    if not klass:
        rec("fail", why="klass_missing")
        return 5

    # 4) 等四帧（gate 侧 tcp_ack_sent）——客户端自动链路，不打任何 invoke
    global GATE_OFF
    try:
        GATE_OFF = 0
        # 先把已有内容读掉，只看增量
        gate_new_events()
    except Exception:
        GATE_OFF = 0
    dl = time.time() + 300
    got = False
    t_ack = None
    counters = {}
    while time.time() < dl:
        for o in gate_new_events():
            ev = o.get("ev")
            counters[ev] = counters.get(ev, 0) + 1
            if ev == "tcp_ack_sent" and not got:
                got = True
                t_ack = time.time()
                rec("tcp_ack", frames=o.get("frames"), detail=o)
        if got:
            break
        time.sleep(0.2)
    rec("gate_events", seen=got, counters=counters)
    if not got:
        rec("fail", why="tcp_ack_timeout")
        rec("client_log_hits", hits=log_hits(lg))
        return 6

    # 5) 四帧后立即 scanmem；连扫 4 轮（GC / 池回收窗口）
    for rnd in range(4):
        if rnd:
            time.sleep(0.8)
        try:
            sm = post({"cmd": "scanmem", "klass": hex(klass), "limit": 64, "maxmb": 3072}, timeout=60.0)
        except Exception as e:
            rec("scanmem", round=rnd, err=str(e))
            continue
        hits = sm.get("hits") or []
        rec("scanmem", round=rnd, count=sm.get("count"), shown=len(hits),
            dt_ack=round(time.time() - t_ack, 2) if t_ack else None)
        good = []
        for h in hits[:48]:
            a = int(h, 16)
            if a < 0x100000000:            # 托管堆预筛（.data 句柄表 / klass 静态区都低地址）
                continue
            head = peek(a, 16)
            if u64(head[0:16]) != klass:
                continue
            mon = u64(head[16:32]) if len(head) >= 32 else None
            if mon != 0:
                continue
            good.append(a)
        rec("filtered", round=rnd, n=len(good), addrs=[hex(x) for x in good[:8]])
        for a in good[:4]:
            raw = peek(a + 0x20, 0x48)     # +0x20 data … +0x68 覆盖四字段
            b = bytes.fromhex(raw) if raw else b""
            def at(off):
                return b[off] if len(b) > off else None
            rec("fields", addr=hex(a),
                data=hex(u64(raw[0:16])) if raw and len(raw) >= 16 else None,
                reconnect=at(0x09),        # +0x29 - 0x20 = 0x09
                b44=at(0x0C), b52=at(0x14), b60=at(0x1C),
                raw_0x20_0x68=raw[:144])
        if good:
            break

    rec("client_log_hits", hits=log_hits(lg))
    rec("done", log=lg)
    OUT.close()
    print("done → %s" % OUT.name)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
