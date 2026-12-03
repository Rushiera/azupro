# -*- coding: utf-8 -*-
"""向 127.0.0.1:<port> 发若干个 UDP 探针包（验证「外部进程 → 游戏进程 UDP 到达性」）。

用法：py-run udp_send_probe.py <port> [count]
判据：客户端 azur_agent.log 出现 `UDPTEST recv n=... peer=...` = 到达链路正常。
"""
import socket
import sys
import time

port = int(sys.argv[1]) if len(sys.argv) > 1 else 32099
count = int(sys.argv[2]) if len(sys.argv) > 2 else 3
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
for i in range(count):
    payload = b"\x00\x00\x00\x25" + ("probe-%d" % i).encode()
    n = s.sendto(payload, ("127.0.0.1", port))
    print("sent", n, "to", port, "iter", i)
    time.sleep(0.3)
s.close()
print("PROBE_SENT", count)
