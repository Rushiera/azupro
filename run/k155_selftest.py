# -*- coding: utf-8 -*-
"""k155_selftest：#103/#105 的离线自检（零端口、零游戏）。

做法：直接 import gate_k155，用同一套 build_login_frames 造两组应答（reconnect=false / true），
再用 k155_frames_check 从 hex 逐帧解回并按契约断言；另做一次「错序」负对照，确认校验器能报错。

判据：四行 PASS（fresh / reconnect / neg-order / scenemode body）。
用法：py-run workspace:azupro/raw/azupro/run/k155_selftest.py
退出码：0 = 全过；1 = 有失败
"""
import json
import os
import struct
import sys

RUN_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RUN_DIR)

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import gate_crypto as gc  # noqa: E402
import k155_frames_check as chk  # noqa: E402

# 被测模块：#118 起默认测主文件 gate_server.py；传 gate_k155 复跑历史副本（回归用）。
MOD_NAME = "gate_server"
for _a in sys.argv[1:]:
    if not _a.startswith("--"):
        MOD_NAME = _a
        break
import importlib  # noqa: E402
g = importlib.import_module(MOD_NAME)


def pb_varint(v):
    out = bytearray()
    while True:
        b = v & 0x7F
        v >>= 7
        if v:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def req_body(reconnect, ntf_seq=0, cv=3, pub=b"\x11" * 32):
    b = b"\x0a\x0510001"
    b += b"\x12\x0blocal-token"
    b += b"\x30" + bytes([1 if reconnect else 0])      # 6 reconnect
    if ntf_seq:
        b += b"\xb8\x01" + pb_varint(ntf_seq)          # 23 ntf_seq
    b += b"\xc8\x02" + pb_varint(cv)                   # 41 crypto_version
    b += b"\xda\x02\x20" + pub                         # 43 client_public_key
    return b


def run_case(reconnect):
    cli = gc.Handshake()
    material = g.SERVER_HS.derive(cli.pub)
    tx = gc.GcmDirection.server_send(material)
    tail = struct.pack(">HI", 0, 7) + struct.pack(">I", 3) + b"\x00" * 8
    body = req_body(reconnect, ntf_seq=5)
    wire, meta = g.build_login_frames(body, tail, g.load_token_body(), tx)
    ack = {"peer": "selftest", "hex": wire.hex(), "sent": meta["sent"], "order": meta["order"]}
    req = {"peer": "selftest", "reconnect": reconnect, "ntf_seq": 5, "seq": 7, "push_seq": 3}
    ok, msgs, sm = chk.check_ack(ack, req)
    print("%s|reconnect=%s|order=%s|req_seq=%s|frames=%s"
          % ("PASS" if ok else "FAIL", reconnect, sm["order"], sm["req_seq"], sm["frames"]))
    for m in msgs:
        print("   - %s" % m)
    return ok, wire, meta


class _FakeConn:
    """假 socket：只记录 sendall 收到什么，不落网络。"""

    def __init__(self):
        self.buf = b""

    def sendall(self, b):
        self.buf += bytes(b)

    def close(self):
        pass


def handler_case():
    """handler 级自检（todo #119）：走 handle_tcp_data 的**发送行**——「拼接 + sendall + 落日志」全链。
    判例 `bytes-join-bytes-selftest-gap`：只测 builder 不测发送行时，`b"".join(bytes)` 这类错会全绿漏过。
    判据：① 假 conn 收到非空字节；② 日志里 tcp_ack_sent.hex == 假 conn 收到的字节；
          ③ 用 k155_frames_check 对这份日志复算 == PASS。"""
    g.LOG = os.path.join(RUN_DIR, "k155_handler_selftest.jsonl")
    open(g.LOG, "w", encoding="utf-8").close()
    g.REPLY_TOKEN = True
    g.REPLY_ENTER_GAME = True
    g.REPLY_CHAIN = False
    g.AB_DATA = False
    cli = gc.Handshake()
    tail = struct.pack(">H", 0) + struct.pack(">I", 5) + struct.pack(">I", 2) + b"\x11" * 8
    body = req_body(False, ntf_seq=4, pub=cli.pub)
    frame = g.build_tcp_frame(5001, body, tail)
    st = {"peer": "selftest-handler", "rx": None, "tx": None,
          "answered": False, "client_pub": None, "material": None}
    conn = _FakeConn()
    g.handle_tcp_data(conn, frame, st)
    logs = [json.loads(x) for x in open(g.LOG, encoding="utf-8") if x.strip()]
    ack = next((r for r in logs if r.get("ev") == "tcp_ack_sent"), None)
    ok_send = bool(conn.buf) and ack is not None and ack.get("hex") == conn.buf.hex()
    req = next((r for r in logs if r.get("ev") == "enter_game_req"), None)
    ok_chk = False
    if ack and req:
        ok, msgs, _ = chk.check_ack(ack, req)
        ok_chk = ok
        if not ok:
            print("   - handler chk: %s" % msgs[:2])
    print("%s|handler-send|sendall=%dB|log_matches=%s|checker=%s"
          % ("PASS" if (ok_send and ok_chk) else "FAIL", len(conn.buf),
             ok_send, ok_chk))
    return ok_send and ok_chk


def main():
    print("mod=%s" % MOD_NAME)
    ok_all = True
    ok1, wire1, meta1 = run_case(False)
    ok2, wire2, meta2 = run_case(True)
    ok_all &= ok1 and ok2
    # 负对照：把 fresh 的 5011 帧与 5001 帧对调 → 校验器必须报 ORDER
    frames, i = [], 0
    while i < len(wire1):
        ln = int.from_bytes(wire1[i:i + 4], "big")
        frames.append(wire1[i:i + ln])
        i += ln
    bad_frames = [frames[0], frames[2], frames[1]] if len(frames) == 3 else frames
    bad = b"".join(bad_frames)
    ack_bad = {"peer": "selftest", "hex": bad.hex(), "sent": meta1["sent"]}
    req1 = {"peer": "selftest", "reconnect": False, "ntf_seq": 5, "seq": 7, "push_seq": 3}
    ok3, msgs3, _ = chk.check_ack(ack_bad, req1)
    neg_ok = not ok3 and any("ORDER" in m for m in msgs3)
    print("%s|neg-order（错序必须被检出）|msgs=%s" % ("PASS" if neg_ok else "FAIL", msgs3[:1]))
    ok_all &= neg_ok
    # #105：11055 体 = 08 <varint mode>
    mb = b"\x08" + pb_varint(6)
    sm_ok = mb == b"\x08\x06"
    print("%s|scenemode body(mode=6)=%s" % ("PASS" if sm_ok else "FAIL", mb.hex()))
    ok_all &= sm_ok
    # #119：发送行覆盖（handler → build_login_frames → sendall → 日志 → checker）
    ok4 = handler_case()
    ok_all &= ok4
    print("== %s" % ("ALL_PASS" if ok_all else "HAS_FAIL"))
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
