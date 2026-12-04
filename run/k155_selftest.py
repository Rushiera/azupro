# -*- coding: utf-8 -*-
"""k155_selftest：#103/#105 的离线自检（零端口、零游戏）。

做法：直接 import gate_k155，用同一套 build_login_frames 造两组应答（reconnect=false / true），
再用 k155_frames_check 从 hex 逐帧解回并按契约断言；另做一次「错序」负对照，确认校验器能报错。

判据：四行 PASS（fresh / reconnect / neg-order / scenemode body）。
用法：py-run workspace:azupro/run/k155_selftest.py
退出码：0 = 全过；1 = 有失败
"""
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
import gate_k155 as g  # noqa: E402
import k155_frames_check as chk  # noqa: E402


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


def main():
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
    print("== %s" % ("ALL_PASS" if ok_all else "HAS_FAIL"))
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
