# -*- coding: utf-8 -*-
"""gate 32001 UDP 探针：记录所有 UDP 包（hex + ASCII + 来源）。
用法：python gate_probe_udp.py
日志：D:\\Mau\\WorkSpace\\azupro\\raw\\azupro\\run\\gate_udp.jsonl
"""
import datetime
import json
import socket

PORT = 32001
LOG = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\gate_udp.jsonl"


def rec(obj):
    obj["t"] = datetime.datetime.now().isoformat(timespec="milliseconds")
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(obj, ensure_ascii=False) + "\n")


def ascii_of(b):
    return "".join(chr(c) if 32 <= c < 127 else "." for c in b)


def main():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("0.0.0.0", PORT))
    s.settimeout(None)
    rec({"ev": "listen_udp", "port": PORT})
    print("udp listening 0.0.0.0:%d" % PORT, flush=True)
    while True:
        data, addr = s.recvfrom(65535)
        rec({
            "ev": "udp",
            "peer": "%s:%d" % addr,
            "len": len(data),
            "hex": data[:512].hex(),
            "ascii": ascii_of(data[:256]),
        })


if __name__ == "__main__":
    main()
