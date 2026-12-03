# -*- coding: utf-8 -*-
"""发一个 UDP 探测包：python send_udp.py <port> [hex|text]

用途：验证「本机进程 → 目标进程 socket」的 loopback UDP 是否可达
（配合 agent 的 udptest 监听 + udpstats 的 fromTest 计数）。
判据：目标侧 fromTest/lastLen 递增即通。
"""
import socket
import sys


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: send_udp.py <port> [payload]")
        return 2
    port = int(sys.argv[1])
    payload = (sys.argv[2] if len(sys.argv) > 2 else "azur-probe").encode("utf-8")
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("127.0.0.1", 0))
    n = s.sendto(payload, ("127.0.0.1", port))
    print("SENT n=%d to 127.0.0.1:%d from %s payload=%r" % (n, port, s.getsockname(), payload))
    s.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
