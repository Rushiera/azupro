# -*- coding: utf-8 -*-
"""k204_task_sync_on_selftest：`--task-sync-on`（9100 / 5001 / both）的离线自检（零端口 / 零游戏）。

为什么存在：2026-12-05 静态 + 日志证据显示「客户端只在约一半连接上重发 9100，而 5001 每条连接都有」，
9853 的触发点从 9100 扩到 5001/both；这条改动必须能在没有游戏的情况下判定对不对——
否则又回到「改了没生效 / 生效了但多发一次」的假绿。

做法：直接 import gate_server，用 `handle_tcp_data` 走真实发送行（含 GCM 加封 → sendall → 落日志），
按模式断言 `task_sync_sent` 的（次数 / why）。

用例：
  A `--task-sync-on 5001`：5001 → push@5001 ×1；同连接再收 9100 → 不再推（每连接一次）
  B `--task-sync-on 9100`（默认）：5001 → 不推；9100 → push@9100 ×1
  C `--task-sync-on both`：5001 → push@5001 ×1；同连接 9100 → 不推
  D `both` 兜底：新连接只发 9100（无 5001）→ push@9100 ×1
  E 哨兵：`--task-sync-every` 关 → 第二条连接的 5001 不再推（每进程一次）

用法：py-run workspace:azupro/raw/azupro/run/k204_task_sync_on_selftest.py
退出码：0 = 全过；1 = 有失败
"""
import importlib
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

g = importlib.import_module("gate_server")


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
    b += b"\x30" + bytes([1 if reconnect else 0])
    if ntf_seq:
        b += b"\xb8\x01" + pb_varint(ntf_seq)
    b += b"\xc8\x02" + pb_varint(cv)
    b += b"\xda\x02\x20" + pub
    return b


class _FakeConn:
    def __init__(self):
        self.buf = b""

    def sendall(self, b):
        self.buf += bytes(b)

    def close(self):
        pass


def new_st(peer):
    return {"peer": peer, "rx": None, "tx": None, "answered": False,
            "client_pub": None, "material": None}


def tail_for(seq):
    return struct.pack(">H", 0) + struct.pack(">I", seq) + struct.pack(">I", 2) + b"\x11" * 8


def setup(on, every, log_name, worldmap=False, wm_sent=0, wm_every=False):
    g.TASK_SYNC = True
    g.TASK_SYNC_ON = on
    g.TASK_SYNC_EVERY = every
    g.TASK_SYNC_SENT[0] = 0
    g.REPLY_TOKEN = True
    g.REPLY_ENTER_GAME = True
    g.REPLY_CHAIN = False
    g.AB_DATA = False
    g.WORLDMAP = worldmap
    g.WM_EVERY = wm_every
    g.WM_SENT[0] = wm_sent
    g.LOG = os.path.join(RUN_DIR, log_name)
    open(g.LOG, "w", encoding="utf-8").close()


def send_5001(st, conn):
    cli = gc.Handshake()
    body = req_body(False, ntf_seq=4, pub=cli.pub)
    frame = g.build_tcp_frame(5001, body, tail_for(7))
    g.handle_tcp_data(conn, frame, st)


def send_9100(st, conn, seq=8):
    """9100 走 GCM 分支（客户端真实形态：flag&4）。

    用**独立的 client→server 方向对象**加封（counter 从 0 起），否则复用 st["tx"]（server→client）
    会被 st["rx"] 解成 InvalidTag——这正是客户端真实方向，也是本节测得到「推没推」的前提。
    """
    tx = gc.GcmDirection.server_recv(st["material"])
    fr = tx.seal(g.build_plain_frame(9100, b"", tail_for(seq)))
    g.handle_tcp_data(conn, fr, st)


def sent(log_path):
    rows = [json.loads(x) for x in open(log_path, encoding="utf-8") if x.strip()]
    return [r for r in rows if r.get("ev") == "task_sync_sent"], rows


def case(name, on, every, steps, worldmap=False, wm_sent=0):
    log = "k204_%s.jsonl" % name
    setup(on, every, log, worldmap=worldmap, wm_sent=wm_sent)
    conns = []
    for step in steps:
        conn = _FakeConn()
        conns.append(conn)
        st = new_st("selftest-%s-%d" % (name, len(conns)))
        for act in step:
            if isinstance(act, (list, tuple)):
                act = act[0]
            if act == "5001":
                send_5001(st, conn)
            elif act == "9100":
                send_9100(st, conn)
    evs, rows = sent(g.LOG)
    return evs, rows


def check(name, on, every, steps, want, worldmap=False, wm_sent=0):
    """want = [(why, n_expected), ...] 的有序列表；按出现顺序比对。"""
    evs, rows = case(name, on, every, steps, worldmap=worldmap, wm_sent=wm_sent)
    got = [(e.get("why"), e.get("n_sent")) for e in evs]
    got_whys = [w for w, _ in got]
    ok = got_whys == [w for w, _ in want]
    n_ok = ok and [n for _, n in got] == list(range(1, len(want) + 1))
    fails = [r for r in rows if r.get("ev") == "task_sync_fail"]
    print("%s|case=%s|on=%s|every=%s|pushes=%s|sent=%s|fail=%d"
          % ("PASS" if (n_ok and not fails) else "FAIL", name, on, every, got_whys,
             sum(1 for r in rows if r.get("ev") == "tcp_ack_sent"), len(fails)))
    if not n_ok:
        print("   want=%s got=%s" % ([w for w, _ in want], got))
    return n_ok and not fails


def main():
    ok = True
    # A：on=5001，5001 推一次；同连接 9100 不再推
    ok &= check("A", "5001", True, [[("5001",), ("9100",)]], [("push@5001", 1)])
    # B：默认 on=9100，5001 不推、9100 推
    ok &= check("B", "9100", True, [[("5001",), ("9100",)]], [("push@9100", 1)])
    # C：both → 5001 先手，9100 不再推
    ok &= check("C", "both", True, [[("5001",), ("9100",)]], [("push@5001", 1)])
    # D：on=9100 时同一连接连收两条 9100 → 只推一次（每连接至多一次）
    ok &= check("D", "9100", True, [["5001", "9100", "9100"]], [("push@9100", 1)])
    # E：哨兵（every=False）→ 只推第一条连接，第二条不推
    ok &= check("E", "5001", False, [[("5001",)], [("5001",)]], [("push@5001", 1)])
    # F：every=True（跨连接重推）→ 两条连接各一次
    ok &= check("F", "5001", True, [[("5001",)], [("5001",)]],
                [("push@5001", 1), ("push@5001", 2)])
    # G：worldmap skip 的 return 不得吞掉场景 9853（2026-12-10 缺陷回归）——
    #    第二条连接 WM_SENT 已置 1 ⇒ 走 skip 分支，仍须 push@scene-skip 一次
    ok &= check("G", "scene", True, [[("5001",), ("9100",)]], [("push@scene-skip", 1)],
                worldmap=True, wm_sent=1)
    print("== %s" % ("ALL_PASS" if ok else "HAS_FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
