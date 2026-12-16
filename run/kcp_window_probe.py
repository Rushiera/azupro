# -*- coding: utf-8 -*-
"""KCP 窗口观察：udpstats / UDP 表 / gate 日志尾部，1 Hz 落 jsonl。

用法：py-run kcp_window_probe.py [seconds]
判据：
  - gate 日志出现 udp(1001) = 客户端发出 KCP 包；
  - 该窗口内 netstat UDP 有游戏 pid 的 socket = socket 存在；
  - udpstats.calls 增长 = 客户端进程在调 recv 系列；udp 增长 = 钩子看到数据。
"""
import json
import subprocess
import sys
import time
import urllib.request

OUT = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\kcp_window_probe.jsonl"
GATE = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\gate_server.jsonl"
DUR = float(sys.argv[1]) if len(sys.argv) > 1 else 55.0


def stats():
    try:
        body = json.dumps({"cmd": "udpstats"}).encode()
        req = urllib.request.Request(
            "http://127.0.0.1:18781/cmd", data=body,
            headers={"Content-Type": "application/json"})
        return json.loads(urllib.request.urlopen(req, timeout=2).read().decode())
    except Exception as e:  # noqa: BLE001
        return {"err": str(e)}


def udp_table():
    try:
        r = subprocess.run(
            ["netstat", "-ano", "-p", "udp"], capture_output=True, text=True,
            encoding="mbcs", errors="replace", timeout=8)
        rows = []
        for line in (r.stdout or "").splitlines():
            s = line.strip()
            if s.upper().startswith("UDP"):
                rows.append(s)
        return rows
    except Exception as e:  # noqa: BLE001
        return ["ERR " + str(e)]


def gate_tail(n=6):
    try:
        lines = open(GATE, encoding="utf-8", errors="replace").read().splitlines()
        out = []
        for ln in lines[-n:]:
            try:
                ev = json.loads(ln)
                keep = {k: ev.get(k) for k in ("ev", "msgId", "cmd", "len", "peer", "t") if k in ev}
                out.append(keep)
            except Exception:  # noqa: BLE001
                out.append({"raw": ln[:120]})
        return out
    except Exception as e:  # noqa: BLE001
        return [{"err": str(e)}]


start = time.time()
n = 0
with open(OUT, "a", encoding="utf-8") as f:
    while time.time() - start < DUR:
        rec = {
            "t": time.strftime("%H:%M:%S"),
            "s": stats(),
            "udp": udp_table(),
            "gate": gate_tail(),
        }
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        n += 1
        time.sleep(1.0)
print("PROBE_DONE", n)
