# -*- coding: utf-8 -*-
"""k212_connledger_selftest：连接台账的真实链路自检（验证 conn / reason / dur_ms / el_ms 真落盘）。

为什么单独一个：台账是 2026-12-09 新加的观测面，`k155_selftest` 只测帧序（不碰 tcp_loop），
所以「新字段真出现在日志里」必须在消费点跑一次才算数（40-DELIVER §二）。

做法：两条连接
  A：发 3 帧（503/504/503）后正常 close      → 期望 reason=eof、rx_frames=3、dur_ms>=300
  B：发 1 帧后用 SO_LINGER(1,0) 强关（RST）  → 期望 reason=recv_err、errno=10054

用法（两段）：
  proc-start workspace:tools/bench/python/python.exe ["D:\\Mau\\WorkSpace\\azupro\\raw\\azupro\\run\\gate_server.py",
             "--log","D:\\Mau\\WorkSpace\\azupro\\raw\\azupro\\run\\k212_selftest.jsonl"]  ready=port:32001
  py-run workspace:azupro/raw/azupro/run/k212_connledger_selftest.py <abs gate 日志>
判据：逐条 PASS / FAIL；末行 ALL_PASS 或 FAIL。
"""
import json
import os
import socket
import struct
import sys
import time

RUN_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RUN_DIR)

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import gate_server as g  # noqa: E402

HOST, PORT = "127.0.0.1", 32001


def send_conn(frames, rst=False):
    s = socket.create_connection((HOST, PORT), timeout=3)
    s.settimeout(3)
    local = s.getsockname()[1]
    for mid in frames:
        s.sendall(g.build_tcp_frame(mid, b""))
        time.sleep(0.15)
    time.sleep(0.25)
    if rst:
        # SO_LINGER(on=1, linger=0) → close 时发 RST（不是 FIN）
        s.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("hh", 1, 0))
    s.close()
    return local


def read_log(path, base=0, min_closed=2, timeout=6.0):
    rows = []
    t0 = time.time()
    while time.time() - t0 < timeout:
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                lines = f.readlines()
            rows = []
            for line in lines[base:]:
                line = line.strip()
                if not line:
                    continue
                try:
                    rows.append(json.loads(line))
                except Exception:
                    pass
            if sum(1 for r in rows if r.get("ev") == "tcp_closed") >= min_closed:
                return rows
        time.sleep(0.2)
    return rows


def main():
    if len(sys.argv) < 2:
        print("usage: k212_connledger_selftest.py <abs gate log>")
        return 2
    path = sys.argv[1]
    base = 0
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            base = sum(1 for _ in f)
    pa = send_conn((503, 504, 503), rst=False)
    pb = send_conn((503,), rst=True)
    rows = read_log(path, base)
    peer_a, peer_b = "%s:%d" % (HOST, pa), "%s:%d" % (HOST, pb)

    closed = {}
    for r in rows:
        if r.get("ev") == "tcp_closed":
            closed[r.get("peer")] = r
    accepts = [r for r in rows if r.get("ev") == "tcp_accept"]
    errs = [r for r in rows if r.get("ev") == "tcp_recv_err"]
    results = []

    def check(name, cond, detail):
        results.append((name, bool(cond), detail))

    check("accept 含 A/B 两条（带 conn）",
          any(a.get("peer") == peer_a for a in accepts) and any(a.get("peer") == peer_b for a in accepts)
          and all(isinstance(a.get("conn"), int) for a in accepts),
          "accepts=%s" % [(a.get("conn"), a.get("peer")) for a in accepts])
    a, b = closed.get(peer_a), closed.get(peer_b)
    check("A 落 tcp_closed", a is not None, "closed=%s" % sorted(closed))
    if a:
        check("A reason=eof", a.get("reason") == "eof", "reason=%s" % a.get("reason"))
        check("A rx_frames=3", a.get("rx_frames") == 3, "rx_frames=%s" % a.get("rx_frames"))
        check("A dur_ms>=300", (a.get("dur_ms") or 0) >= 300, "dur_ms=%s" % a.get("dur_ms"))
        check("A el_ms 自动注入", isinstance(a.get("el_ms"), int), "el_ms=%s" % a.get("el_ms"))
        check("A last_rx.el_ms 在 0..dur",
              bool(a.get("last_rx")) and 0 <= (a["last_rx"].get("el_ms") or -1) <= (a.get("dur_ms") or 0),
              "last_rx=%s" % a.get("last_rx"))
    check("B 落 tcp_closed", b is not None, "closed=%s" % sorted(closed))
    if b:
        check("B reason=recv_err", b.get("reason") == "recv_err", "reason=%s" % b.get("reason"))
        check("B errno=10054", b.get("errno") in (10054, 10053), "errno=%s" % b.get("errno"))
    check("tcp_recv_err 有日志", len(errs) >= 1, "recv_err_events=%d" % len(errs))

    for name, ok, detail in results:
        print("%s|%s|%s" % ("PASS" if ok else "FAIL", name, detail))
    allpass = all(x[1] for x in results)
    print("--- ALL_PASS" if allpass else "--- FAIL")
    return 0 if allpass else 1


if __name__ == "__main__":
    sys.exit(main())
