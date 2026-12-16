# -*- coding: utf-8 -*-
"""k78_wait：等 gate 日志出现 tcp_ack_sent frames=4（可指定起始时刻，避免匹配到旧轮）。

判据：日志里 `"frames": 4` 且 `t >= since` 至少一条。
用法：k78_wait.py <gate.jsonl> [timeoutSec] [sinceHH:MM:SS]
退出码：0 = 等到；1 = 超时
"""
import json
import sys
import time

path = sys.argv[1] if len(sys.argv) > 1 else r"D:\Mau\WorkSpace\azupro\raw\azupro\run\gate_k78.jsonl"
tmo = int(sys.argv[2]) if len(sys.argv) > 2 else 100
since = sys.argv[3] if len(sys.argv) > 3 else ""

t0 = time.time()
while time.time() - t0 < tmo:
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
    except OSError:
        lines = []
    for ln in lines:
        try:
            j = json.loads(ln)
        except Exception:
            continue
        if j.get("ev") != "tcp_ack_sent" or j.get("frames") != 4:
            continue
        if since and str(j.get("t", "")).split("T")[-1] < since:
            continue
        print("FRAMES4|peer=%s|t=%s|ab=%s" % (j.get("peer"), j.get("t"), j.get("ab")))
        print("ELAPSED %.1fs" % (time.time() - t0))
        sys.exit(0)
    time.sleep(1.0)
print("TIMEOUT|no frames=4 in %ds (since=%s)" % (tmo, since or "-"))
sys.exit(1)
