# -*- coding: utf-8 -*-
"""列 32001 的全部占用者 + 当前 TCP 连接（含对端端口与 pid）。

round.py status 只打印第一个占用者，掩盖「TCP/UDP 分属两台闸」与「旧连接还挂在别的进程上」，
2026-12-05 00:50 这一轮就卡在这里：客户端日志 00:49:59 已收到 9103 并进 CutWorld，
而本会话 gate 直到 00:50:03 才 accept 第一连接、且从未推过 9103。
"""
import os
import sys

RUN_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RUN_DIR)

import round as R  # noqa: E402

print("== 占用者 ==")
for proto, pid in R.port_owners(32001):
    name, cmd = R.proc_cmd(pid)
    print("%s pid=%s %s | %s" % (proto, pid, name, (cmd or "")[:110]))

print("== TCP 连接（本地或远端 32001）==")
txt = R.sh(["netstat", "-ano", "-p", "TCP"])
for line in txt.splitlines():
    parts = line.split()
    if len(parts) < 5 or parts[0] != "TCP":
        continue
    if parts[1].endswith(":32001") or parts[2].endswith(":32001"):
        print(" ".join(parts))
