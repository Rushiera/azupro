# -*- coding: utf-8 -*-
"""gate 32001 只读探针：接受连接，记录首包（hex + 可打印 ASCII），不回包。
用法：python gate_probe.py
日志：D:\\Mau\\WorkSpace\\azupro\\raw\\azupro\\run\\gate_probe.jsonl
"""
import datetime
import json
import socket
import threading

PORT = 32001
LOG = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\gate_probe.jsonl"


def rec(obj):
    obj["t"] = datetime.datetime.now().isoformat(timespec="milliseconds")
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(obj, ensure_ascii=False) + "\n")


def ascii_of(b):
    return "".join(chr(c) if 32 <= c < 127 else "." for c in b)


def handle(conn, addr):
    rec({"ev": "accept", "peer": "%s:%d" % addr})
    try:
        conn.settimeout(20)
        total = b""
        for _ in range(4):
            try:
                chunk = conn.recv(4096)
            except socket.timeout:
                break
            if not chunk:
                break
            total += chunk
            rec({
                "ev": "recv",
                "peer": "%s:%d" % addr,
                "len": len(chunk),
                "hex": chunk[:512].hex(),
                "ascii": ascii_of(chunk[:256]),
            })
            if len(total) >= 4096:
                break
        rec({"ev": "done", "peer": "%s:%d" % addr, "total": len(total)})
    except Exception as e:
        rec({"ev": "err", "peer": "%s:%d" % addr, "error": str(e)})
    finally:
        try:
            conn.close()
        except Exception:
            pass


def main():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("0.0.0.0", PORT))
    s.listen(16)
    rec({"ev": "listen", "port": PORT})
    print("listening 0.0.0.0:%d" % PORT, flush=True)
    while True:
        conn, addr = s.accept()
        threading.Thread(target=handle, args=(conn, addr), daemon=True).start()


if __name__ == "__main__":
    main()
