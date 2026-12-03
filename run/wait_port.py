# -*- coding: utf-8 -*-
"""等 127.0.0.1:port 可连：python wait_port.py <port> [wait_sec]

为什么不用固定 sleep：游戏从启动到 dwmapi 加载并起 HTTP 服务 40–90 s 波动。
判据：打印 PORT_UP=<秒> 或 NO_PORT。
"""
import socket
import sys
import time


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: wait_port.py <port> [sec]")
        return 2
    port = int(sys.argv[1])
    wait = float(sys.argv[2]) if len(sys.argv) > 2 else 90.0
    t0 = time.time()
    while time.time() - t0 < wait:
        s = socket.socket()
        s.settimeout(0.4)
        try:
            s.connect(("127.0.0.1", port))
            print("PORT_UP=%.1fs" % (time.time() - t0))
            return 0
        except OSError:
            pass
        finally:
            s.close()
        time.sleep(0.5)
    print("NO_PORT waited=%.0fs" % (time.time() - t0))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
