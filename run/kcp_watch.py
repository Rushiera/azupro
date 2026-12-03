# -*- coding: utf-8 -*-
"""常驻 KCP 窗口观察（proc-start 用）：0.5 Hz 采样 gate 日志 / UDP 表 / udpstats。

用法：python kcp_watch.py [seconds]
产物：run/kcp_watch.jsonl（每次一行；只留 32001 / 36700 相关行，控制体积）
判据：
  - gate 出现 udp(1001) → 客户端发出 KCP 包；
  - 该时刻前后 UDP 表有 36700 的 socket（本地端口=gate 看到的 peer 端口）→ socket 存在；
  - udpstats.fromGate / len189 增长 → 客户端进程收到 gate 的包；
  - udpstats.calls 增长速率 → recv 循环活性。
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "kcp_watch.jsonl")
GATE = os.path.join(ROOT, "gate_server.jsonl")
GAME_PID = "36700"
DUR = float(sys.argv[1]) if len(sys.argv) > 1 else 600.0


def stats():
    try:
        body = json.dumps({"cmd": "udpstats"}).encode()
        req = urllib.request.Request(
            "http://127.0.0.1:18781/cmd", data=body,
            headers={"Content-Type": "application/json"})
        return json.loads(urllib.request.urlopen(req, timeout=2).read().decode())
    except Exception as e:  # noqa: BLE001
        return {"err": str(e)}


def udp_rels():
    try:
        r = subprocess.run(
            ["netstat", "-ano", "-p", "udp"], capture_output=True, text=True,
            encoding="mbcs", errors="replace", timeout=6)
        rows = []
        for line in (r.stdout or "").splitlines():
            s = line.strip()
            if s.upper().startswith("UDP") and ("32001" in s or GAME_PID in s):
                rows.append(s)
        return rows
    except Exception as e:  # noqa: BLE001
        return ["ERR " + str(e)]


def gate_events(n=8):
    try:
        lines = open(GATE, encoding="utf-8", errors="replace").read().splitlines()
        out = []
        for ln in lines[-n:]:
            try:
                ev = json.loads(ln)
                out.append({k: ev.get(k) for k in ("ev", "msgId", "cmd", "len", "peer", "t") if k in ev})
            except Exception:  # noqa: BLE001
                pass
        return out
    except Exception as e:  # noqa: BLE001
        return [{"err": str(e)}]


start = time.time()
with open(OUT, "a", encoding="utf-8") as f:
    while time.time() - start < DUR:
        rec = {"t": time.strftime("%H:%M:%S"), "s": stats(), "u": udp_rels(), "g": gate_events()}
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        f.flush()
        time.sleep(0.5)
print("WATCH_DONE")
