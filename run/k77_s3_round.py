# -*- coding: utf-8 -*-
"""k77_s3_round：#77 的第二条判据——`v14sig_s3` 在**真实 KCP 窗口**里不崩 + 四帧复现 + `rva` 命令可用。

为什么单独写：known_good 换指针的规则是「一次真机 A/B」，而 A/B 的部分证据（四帧、崩没崩）
是**时间序列**，事后翻日志容易把「对方进程」和「自己进程」的行混在一起。本脚本把三条判据
钉在一个时间窗内，输出一条 verdict。

判据（跑之前写死；回执按这个读）
  ① `rva` 命令：`{"cmd":"rva3f131c0"}` → `want == "0x3f131c0"` 且 `hits` 非空
  ② 四帧复现：gate 日志出现 `tcp_ack_sent`（frames>=4）——5014+5001+5015+5011 全发
  ③ 不崩：四帧之后继续采样 `settle` 秒，`ping` 全部成功且游戏进程仍在
  任一不满足 → `fail` + 原因；被前置条件挡住（无 agent / 无 gate 日志 / 无游戏）→ `blocked`

用法
  py-run workspace:azupro/raw/azupro/run/k77_s3_round.py --gate-log D:/Mau/WorkSpace/azupro/raw/azupro/run/gate_k77.jsonl --settle 40
前置：gate 已在 32001 跑（带 --reply-token --reply-enter-game --udp-login --gcm-echo）、游戏已起。
输出：run/k77_s3_round.jsonl
"""
import json
import os
import sys
import time
import urllib.request

RUN = os.path.dirname(os.path.abspath(__file__))
AGENT = "http://127.0.0.1:18781"
CLIENT_DIR = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\PersistentDataPath\Log"
GAME_EXE = "AzurPromiliaJP.exe"
OUT_PATH = os.path.join(RUN, "k77_s3_round.jsonl")

T0 = time.time()
F = None


def rec(ev, **kw):
    o = {"ev": ev, "t": round(time.time() - T0, 3), "wall": time.strftime("%H:%M:%S")}
    o.update(kw)
    F.write(json.dumps(o, ensure_ascii=False) + "\n")
    F.flush()


def post(obj, timeout=30.0):
    data = json.dumps(obj).encode("utf-8")
    req = urllib.request.Request(AGENT + "/cmd", data=data,
                                headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def game_running():
    try:
        import subprocess
        r = subprocess.run(["C:\\Windows\\System32\\tasklist.exe", "/FI",
                            "IMAGENAME eq " + GAME_EXE],
                           capture_output=True, timeout=20)
        return GAME_EXE in (r.stdout or b"").decode("mbcs", "replace")
    except Exception:
        return False


def gate_events(path, off):
    """读 gate 日志从 off 起的新行，返回 (events, newoff)。"""
    evs = []
    try:
        with open(path, "rb") as f:
            f.seek(off)
            raw = f.read()
            newoff = off + len(raw)
        for line in raw.decode("utf-8", "replace").splitlines():
            line = line.strip()
            if not line.startswith("{"):
                continue
            try:
                evs.append(json.loads(line))
            except Exception:
                pass
    except Exception:
        return evs, off
    return evs, newoff


def newest_log_start(after):
    """返回创建时刻 > after 的最新 MJLog 路径（防挑到旧进程日志）。"""
    try:
        best = None
        for name in os.listdir(CLIENT_DIR):
            if not name.startswith("MJLog_"):
                continue
            p = os.path.join(CLIENT_DIR, name)
            c = os.path.getctime(p)
            if c > after and (best is None or c > best[0]):
                best = (c, p)
        return best[1] if best else None
    except Exception:
        return None


def log_has(path, needle):
    try:
        with open(path, "rb") as f:
            return needle.encode("utf-8", "replace") in f.read()
    except Exception:
        return False


def main(argv):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    gate_log = os.path.join(RUN, "gate_k77.jsonl")
    settle = 40
    wait_round = 420
    for i, a in enumerate(argv):
        if a == "--gate-log" and i + 1 < len(argv):
            gate_log = argv[i + 1]
        if a == "--settle" and i + 1 < len(argv):
            settle = int(argv[i + 1])
        if a == "--wait-round" and i + 1 < len(argv):
            wait_round = int(argv[i + 1])

    global F
    F = open(OUT_PATH, "w", encoding="utf-8")
    rec("start", gate_log=gate_log, settle=settle)

    gate_off = os.path.getsize(gate_log) if os.path.exists(gate_log) else 0
    rec("gate_base", off=gate_off, exists=os.path.exists(gate_log))

    # 1) 等 agent（游戏注入后 18781 才有响应）
    t_end = time.time() + 420
    up = None
    while time.time() < t_end:
        try:
            info = json.loads(urllib.request.urlopen(AGENT + "/", timeout=2).read()
                              .decode("utf-8", "replace"))
            up = info
            break
        except Exception:
            time.sleep(2.0)
    if not up:
        rec("fail", why="agent_not_up")
        print("FAIL|AGENT_NOT_UP|等 420 s 18781 未就绪")
        return 5
    rec("agent_up", pid=up.get("pid"), build=up.get("build"))

    # 2) 等本轮新日志出现 pagePlatformLogin
    t_end = time.time() + 420
    logp = None
    while time.time() < t_end:
        if logp is None:
            logp = newest_log_start(T0)
        if logp and log_has(logp, "pagePlatformLogin"):
            break
        time.sleep(2.0)
    rec("platform_login", log=os.path.basename(logp) if logp else None,
        ok=bool(logp and log_has(logp, "pagePlatformLogin")))

    # 3) 等 gate 首条 KCP（udp conv=1 cmd=81）
    t_end = time.time() + wait_round
    first_kcp = None
    saw = []
    while time.time() < t_end:
        evs, gate_off = gate_events(gate_log, gate_off)
        for e in evs:
            saw.append(e.get("ev"))
            if e.get("ev") == "udp" and e.get("conv") == 1 and e.get("cmd") == 81:
                first_kcp = e
        if first_kcp:
            break
        time.sleep(0.4)
    rec("udp_first", got=bool(first_kcp), ev=first_kcp, gate_events=saw[-12:])
    if not first_kcp:
        rec("fail", why="no_kcp_round")
        print("BLOCK|NO_KCP_ROUND|%ds 内 gate 未收到 udp conv=1 cmd=81（%s）" % (wait_round, gate_log))
        return 3

    # 4) 窗口内验 rva 命令（s3 的核心收益）
    rva = None
    try:
        rva = post({"cmd": "rva3f131c0"}, timeout=40)
    except Exception as e:
        rva = {"err": str(e)}
    rec("rva", resp=rva)
    want = str((rva or {}).get("want", "")).lower().replace("0x", "")
    hits = (rva or {}).get("hits") or []
    rva_ok = (want == "3f131c0") and bool(hits)
    rec("rva_verdict", ok=rva_ok, want=(rva or {}).get("want"), hits=len(hits))

    # 5) 等四帧 tcp_ack_sent
    t_end = time.time() + 120
    four = None
    while time.time() < t_end:
        evs, gate_off = gate_events(gate_log, gate_off)
        for e in evs:
            saw.append(e.get("ev"))
            if e.get("ev") == "tcp_ack_sent":
                four = e
        if four and int(four.get("frames", 0)) >= 4:
            break
        time.sleep(0.4)
    rec("four_frames", got=bool(four), frames=(four or {}).get("frames"),
        gate_events=saw[-16:])

    # 6) 不崩：settle 内持续 ping
    ok_ping = 0
    bad_ping = 0
    game_gone = 0
    t_end = time.time() + settle
    while time.time() < t_end:
        try:
            post({"cmd": "ping"}, timeout=5)
            ok_ping += 1
        except Exception:
            bad_ping += 1
        if not game_running():
            game_gone += 1
        time.sleep(1.0)
    alive = game_running()
    rec("settle", ok=ok_ping, bad=bad_ping, game_gone=game_gone, alive=alive, secs=settle)

    pass_all = rva_ok and bool(four) and int((four or {}).get("frames", 0)) >= 4 \
        and bad_ping == 0 and alive
    rec("verdict", pass_=pass_all, rva=rva_ok, four=bool(four),
        frames=(four or {}).get("frames"), bad_ping=bad_ping, alive=alive)
    print("VERDICT|%s|rva=%s four=%s frames=%s bad_ping=%s alive=%s settle=%ds"
          % ("PASS" if pass_all else "FAIL", rva_ok, bool(four),
             (four or {}).get("frames"), bad_ping, alive, settle))
    return 0 if pass_all else 5


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
