# -*- coding: utf-8 -*-
"""发一个 UDP 包到 127.0.0.1:<port>，验证进程内 socket 能否收到。用法: py udp_send.py [port] [text]"""
import socket
import sys

port = int(sys.argv[1]) if len(sys.argv) > 1 else 32099
text = sys.argv[2] if len(sys.argv) > 2 else "PING-UDPTEST"
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
s.sendto(text.encode(), ("127.0.0.1", port))
print("sent %d bytes to 127.0.0.1:%d" % (len(text), port))
