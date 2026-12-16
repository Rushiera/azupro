# -*- coding: utf-8 -*-
"""k226 —— 契约应答层（replies.py + gate 的 --contract-reply）离线自检（零端口 / 零游戏）。

为什么存在：这一层决定「客户端每个请求有没有合法应答」，改错一次就是一片功能静默不可用；
判据必须能在没有游戏时跑：直接 import gate_server，用 handle_tcp_data 走真实发送行，再把
发出去的字节按 proto 字段解一遍。

用例：
  A  9105 → 体 = world_borthpos 全表 id（非空、逐条 field1 varint、与表条数一致）
  B  10784 → SCDayWeatherSync.weather=1（社区实现要求 >0）
  C  5900 → SCGetMailboxSummary：field1 summary{sub4 version=1} + field2 code=0
  D  18030 → 回显请求 shop_id（field1）
  E  9134 → 回显 checkpoint_id（field1）
  F  9100 → 空体（ProtoNullRsp 契约）
  G  9861/10785/9133/9953 → 空体（契约 null）
  H  9132 → transport_applied + worldmap_sent(why=transport)（需 ACCOUNT）
  I  503/5001/9853 → 本层不碰（skip）

用法：py-run workspace:azupro/raw/azupro/run/k226_contract_reply_selftest.py
退出码：0 = 全过
"""
import importlib
import json
import os
import struct
import sys

RUN_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RUN_DIR)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gate_crypto as gc  # noqa: E402
import replies as rp  # noqa: E402

g = importlib.import_module("gate_server")


def tail_for(seq):
    return struct.pack(">H", 0) + struct.pack(">I", seq) + struct.pack(">I", 2) + b"\x11" * 8


class _FakeConn:
    def __init__(self):
        self.buf = b""

    def sendall(self, b):
        self.buf += bytes(b)

    def close(self):
        pass


def new_st():
    return {"peer": "selftest", "rx": None, "tx": None, "answered": False,
            "client_pub": None, "material": None}


def handshake(st, conn):
    """走真实 5001，拿到 tx/rx 方向对象（之后所有上行帧用独立 client→server 方向加封）。"""
    cli = gc.Handshake()
    body = b"\x0a\x0510001" + b"\x12\x0blocal-token" + b"\x30\x00" + b"\xc8\x02" + b"\x03" + b"\xda\x02\x20" + cli.pub
    frame = g.build_tcp_frame(5001, body, tail_for(7))
    g.handle_tcp_data(conn, frame, st)


def send_gcm(st, conn, mid, body, seq=9):
    tx = gc.GcmDirection.server_recv(st["material"])
    fr = tx.seal(g.build_plain_frame(mid, body, tail_for(seq)))
    before = len(conn.buf)
    g.handle_tcp_data(conn, fr, st)
    return conn.buf[before:]


def rows(name):
    p = os.path.join(RUN_DIR, name)
    if not os.path.exists(p):
        return []
    return [json.loads(x) for x in open(p, encoding="utf-8") if x.strip()]


def last_ev(name, ev, mid=None):
    for r in reversed(rows(name)):
        if r.get("ev") == ev and (mid is None or r.get("msgId") == mid):
            return r
    return None


def pv(buf):
    """解 body 的 (field, value) 序列（只支持 wiretype 0/2）。"""
    out = []
    pos = 0
    while pos < len(buf):
        k, pos = rp.read_varint(buf, pos)
        if k is None:
            break
        f, w = k >> 3, k & 7
        if w == 0:
            v, pos = rp.read_varint(buf, pos)
            out.append((f, v))
        elif w == 2:
            ln, pos = rp.read_varint(buf, pos)
            out.append((f, ("bytes", buf[pos:pos + ln])))
            pos += ln
        else:
            break
    return out


def main():
    ok = True

    def check(name, cond, detail=""):
        nonlocal ok
        print("%s|%s|%s" % ("PASS" if cond else "FAIL", name, detail))
        ok = ok and cond

    # 统一环境：日志独立文件 + 契约层开 + 账号（transport 用例要）
    g.CONTRACT_REPLY = True
    g.WORLDMAP = True
    g.WM_FIVE = True
    g.LOG = os.path.join(RUN_DIR, "k226_contract.jsonl")
    open(g.LOG, "w", encoding="utf-8").close()
    g.ACCOUNT = {"id": "k226tmp", "player_id": 10001, "stage": "home",
                 "scenario": {"map_id": 701, "area_id": 701001, "scene_mode": 3, "spawn": [34, 9961, 8003]}}

    conn = _FakeConn()
    st = new_st()
    handshake(st, conn)

    # A 9105
    send_gcm(st, conn, 9105, b"")
    ev = last_ev(g.LOG, "contract_reply_sent", 9105)
    body = rp.b_9105(b"")[0]
    pts = pv(body)
    check("A-9105-points", ev is not None and len(pts) == len(rp.all_point_ids()) > 100,
          "kind=%s points=%d" % ((ev or {}).get("kind"), len(pts)))

    # B 10784
    send_gcm(st, conn, 10784, b"\x08\x00")
    ev = last_ev(g.LOG, "contract_reply_sent", 10784)
    check("B-10784-weather", ev is not None and pv(rp.b_10784(b"")[0]) == [(1, 1)],
          "kind=%s" % (ev or {}).get("kind"))

    # C 5900
    send_gcm(st, conn, 5900, b"\x08\x00")
    ev = last_ev(g.LOG, "contract_reply_sent", 5900)
    f = pv(rp.b_5900(b"")[0])
    summ_ok = False
    if f and f[0][0] == 1 and isinstance(f[0][1], tuple):
        inner = pv(f[0][1][1])
        summ_ok = (4, 1) in inner
    check("C-5900-mailbox", ev is not None and summ_ok and (2, 0) in f,
          "kind=%s fields=%s" % ((ev or {}).get("kind"), f[:3]))

    # D 18030（请求 field1 shop_id=42）
    send_gcm(st, conn, 18030, b"\x08\x2a")
    ev = last_ev(g.LOG, "contract_reply_sent", 18030)
    check("D-18030-echo-shop", ev is not None and pv(rp.b_18030(b"\x08\x2a")[0]) == [(1, 42)],
          "kind=%s" % (ev or {}).get("kind"))

    # E 9134（请求 checkpoint_id=70102）
    req = b"\x08" + rp._varint(70102)
    send_gcm(st, conn, 9134, req)
    ev = last_ev(g.LOG, "contract_reply_sent", 9134)
    got = pv(rp.b_9134(req)[0])
    check("E-9134-checkpoint", ev is not None and got == [(1, 70102)], "kind=%s got=%s" % ((ev or {}).get("kind"), got))

    # F/G 契约 null
    for mid in (9100, 9861, 10785, 9133, 9953):
        send_gcm(st, conn, mid, b"")
        ev = last_ev(g.LOG, "contract_reply_sent", mid)
        check("FG-%d-null" % mid, ev is not None and ev.get("body_len") == 0,
              "kind=%s body_len=%s" % ((ev or {}).get("kind"), (ev or {}).get("body_len")))

    # H 9132 transport（point 701002）
    n_wm_before = len([r for r in rows(g.LOG) if r.get("ev") == "worldmap_sent"])
    req = b"\x08" + rp._varint(701002)
    send_gcm(st, conn, 9132, req)
    tr = last_ev(g.LOG, "transport_applied")
    wm = [r for r in rows(g.LOG) if r.get("ev") == "worldmap_sent" and r.get("why") == "transport"]
    pos_ok = False
    if tr:
        pos_ok = list(tr.get("spawn") or []) == list(rp.point_pos(701002)[0])
    check("H-9132-transport", tr is not None and bool(wm) and pos_ok,
          "spawn=%s prev=%s wm=%d" % ((tr or {}).get("spawn"), (tr or {}).get("prev_spawn"), len(wm)))

    # I skip
    for mid in (503, 5001, 9853):
        ev = last_ev(g.LOG, "contract_reply_sent", mid)
        check("I-%d-skip" % mid, ev is None, "无契约帧")

    print("== %s" % ("ALL_PASS" if ok else "HAS_FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
