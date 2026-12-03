# -*- coding: utf-8 -*-
"""最小 KCP 观察闸（#64 专用）：只做「收包记账 + ACK + 活着证明」。

为什么不复用 gate_server.py：20:04 轮之后 32001 由 gate_server 持有但不再产生任何 udp 日志
（进程活着、端点绑定、客户端仍在发），无法排除闸自身状态；本脚本把变量压到最小：
   UDP 127.0.0.1:32001 收包 → 逐包写日志 → 回 KCP ACK（48 B：8 前缀 + 24 头 + 16 载荷）
   TCP 127.0.0.1:32001 只 accept + 记录（不回 5014；KCP 窗口在 TCP 之前）
   心跳每 5 s 写一行 `hb`
日志格式与 gate_server.jsonl 兼容（ev/peer/conv/cmd/sn/t）。
用法：python gate_kcp_probe.py --log <path>
"""
import json
import os
import socket
import struct
import sys
import threading
import time

LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gate_k64.jsonl")
POKE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gate_poke.json")
for _i, _a in enumerate(sys.argv):
    if _a == "--log" and _i + 1 < len(sys.argv):
        LOG = os.path.abspath(sys.argv[_i + 1])
LOCK = threading.Lock()
CMD_PUSH, CMD_ACK = 81, 82


def log(obj):
    obj["t"] = time.strftime("%Y-%m-%dT%H:%M:%S") + (".%03d" % (int(time.time() * 1000) % 1000))
    with LOCK:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(obj, ensure_ascii=False) + "\n")


def parse(data):
    if len(data) < 32:
        return None
    off = 0
    # 8 字节 UdpSignature 前缀（客户端实测全 0）
    for cand in (8, 0):
        if len(data) >= cand + 24:
            conv, cmd, frg, wnd, ts, sn, una, ln = struct.unpack("<IBBHIIII", data[cand:cand + 24])
            if 0 < conv < 65536 and cmd in (81, 82, 83, 84):
                return cand, conv, cmd, frg, wnd, ts, sn, una, ln
    return None


def build_seg(conv, cmd, frg, wnd, ts, sn, una, payload, off=8):
    body = struct.pack("<IBBHIIII", conv, cmd, frg, wnd, ts, sn, una, len(payload)) + payload
    return b"\x00" * off + body


def udp_loop(sock):
    max_sn = -1
    ack_seq = 0
    n = 0
    while True:
        try:
            data, addr = sock.recvfrom(65535)
        except OSError as e:
            log({"ev": "udp_recv_err", "err": str(e)})
            continue
        n += 1
        peer = "%s:%d" % addr
        p = parse(data)
        if p is None:
            log({"ev": "udp_unknown", "peer": peer, "len": len(data), "hex": data[:64].hex()})
            continue
        off, conv, cmd, frg, wnd, ts, sn, una, ln = p
        log({"ev": "udp", "peer": peer, "off": off, "len": len(data), "conv": conv,
             "cmd": cmd, "frg": frg, "sn": sn, "una": una, "plen": ln, "n": n})
        if cmd == CMD_PUSH:
            max_sn = max(max_sn, sn)
            ack_seq += 1
            ts_now = int(time.time() * 1000) & 0xFFFFFFFF
            ack_pl = struct.pack("<I", sn)
            ack = build_seg(conv, CMD_ACK, 0, 256, ts_now, ack_seq, max_sn + 1, ack_pl, off)
            try:
                sock.sendto(ack, addr)
                log({"ev": "ack_sent", "peer": peer, "una": max_sn + 1,
                     "ack_payload_sn": sn, "seg_sn": ack_seq, "seglen": len(ack)})
            except OSError as e:
                log({"ev": "ack_err", "peer": peer, "err": str(e)})


def tcp_loop(sock):
    while True:
        try:
            c, addr = sock.accept()
        except OSError:
            return
        log({"ev": "tcp_accept", "peer": "%s:%d" % addr})

        def serve(conn=c, peer=addr):
            try:
                conn.settimeout(1.0)
                t0 = time.time()
                while time.time() - t0 < 30:
                    try:
                        d = conn.recv(65535)
                    except socket.timeout:
                        continue
                    except OSError:
                        break
                    if not d:
                        break
                    log({"ev": "tcp_data", "peer": "%s:%d" % peer, "len": len(d)})
            finally:
                try:
                    conn.close()
                except Exception:
                    pass
        threading.Thread(target=serve, daemon=True).start()


def hb_loop():
    while True:
        time.sleep(5)
        log({"ev": "hb", "pid": os.getpid()})


def poke_loop(sock):
    """gate_poke.json 变化即用**同一个** 32001 socket 发包（源端口 = 32001，客户端 connected-UDP 才认）。

    判据：日志出现 `poke_sent`（不是「文件写了」）。启动时把 last 初始化成当前 mtime，防重放旧文件。
    """
    try:
        last = os.path.getmtime(POKE)
    except OSError:
        last = 0.0
    while True:
        time.sleep(0.2)
        try:
            m = os.path.getmtime(POKE)
        except OSError:
            continue
        if m <= last:
            continue
        last = m
        try:
            with open(POKE, encoding="utf-8") as f:
                spec = json.load(f)
            host = spec.get("host", "127.0.0.1")
            port = int(spec.get("port"))
            raw = bytes.fromhex(spec.get("hex", ""))
            cnt = int(spec.get("count", 1))
            gap = int(spec.get("interval_ms", 0)) / 1000.0
        except Exception as e:
            log({"ev": "poke_bad", "err": str(e)})
            continue
        for _ in range(cnt):
            try:
                sock.sendto(raw, (host, port))
                log({"ev": "poke_sent", "tag": spec.get("tag"), "host": host,
                     "port": port, "len": len(raw)})
            except OSError as e:
                log({"ev": "poke_err", "port": port, "err": str(e)})
            if gap:
                time.sleep(gap)


def main():
    u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    u.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    u.bind(("127.0.0.1", 32001))
    # 防 ICMP 10054 杀死 udp 线程（poke 打到无人监听端口时会出现）：见判例 udp-recv-10054-thread-death
    # 注意：本 Python 的 socket 模块没有 SIO_UDP_CONNRESET 常量，直接用数值 0x9800000C。
    try:
        u.ioctl(0x9800000C, False)
    except Exception as e:
        log({"ev": "conreset_off_fail", "err": str(e)})
    t = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    t.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    t.bind(("127.0.0.1", 32001))
    t.listen(8)
    log({"ev": "listen", "pid": os.getpid(), "tcp": 32001, "udp": 32001, "impl": "kcp_probe"})
    threading.Thread(target=tcp_loop, args=(t,), daemon=True).start()
    threading.Thread(target=hb_loop, daemon=True).start()
    threading.Thread(target=poke_loop, args=(u,), daemon=True).start()
    udp_loop(u)


if __name__ == "__main__":
    main()
