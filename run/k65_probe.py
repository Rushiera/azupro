# -*- coding: utf-8 -*-
"""KCP 收包返回值记账探针 v5（todo #65）。

判据（#65 给定，一轮窗口后）：
  rxPkts >= 1                  → gate 的字节**到了客户端 socket 且被读走**（断点在消息层 / KCP 内部）
  rxPkts == 0 且 rxEagain 大   → 包**没到该 socket**（断点在网络 / 端点）
  反例对照 tcpPkts > 0         → 钩子本身活着（排除「观测面假 0」）

相对 v4（k64d）的三处改动：
 P1 采样线程独立：每 0.15 s 读一次 `udpstats`，把 rxPkts/rx48/tcpPkts/rxEagain 打上时间轴；
    主线程被 scanmem/getfield 拖慢也不丢证据（上一轮 poke 后 1.4 s 进程退出，主线程采样全丢）。
 P2 gate 侧最小闸**每收一个 push 回一个 ACK**（48 B）→ 窗口内天然有 7 个 gate→客户端字节，
    不依赖 poke 就足以判 rxPkts。
 P3 poke 由 gate_kcp_probe.py 的 poke_loop 用**同一个 32001 socket** 发出（源端口 32001）。

输出 run/k65_probe.jsonl（append）
"""
import json
import os
import struct
import threading
import time
import urllib.request

AGENT = "http://127.0.0.1:18781"
RUN = os.path.dirname(os.path.abspath(__file__))
POKE = os.path.join(RUN, "gate_poke.json")
GATE_LOG = os.path.join(RUN, "gate_k65.jsonl")
OUT = os.path.join(RUN, "k65_probe.jsonl")
CLIENT_DIR = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\PersistentDataPath\Log"

T0 = time.time()
F = open(OUT, "a", encoding="utf-8")
LOCK = threading.Lock()
STOP = threading.Event()

POKE_KCP = ("0000000000000000" "01000000" "51" "00" "0100" "00200000"
            "00000000" "00000000" "10000000" "4142434445464748494a4b4c4d4e4f50")
# 8 零前缀 + conv1 + cmd81(frg0,wnd256,ts8192,sn0,una0,len16) + 16 B 明文载荷 → 段长 48 B


def rec(ev, **kw):
    o = {"ev": ev, "t": round(time.time() - T0, 3), "wall": time.strftime("%H:%M:%S")}
    o.update(kw)
    with LOCK:
        F.write(json.dumps(o, ensure_ascii=False) + "\n")
        F.flush()


def post_json(obj, timeout=4.0):
    data = json.dumps(obj).encode("utf-8")
    req = urllib.request.Request(AGENT + "/cmd", data=data,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read().decode("utf-8", "replace")
    try:
        return json.loads(body)
    except Exception:
        return {"ok": True, "raw": body}


def get_json(path, timeout=2.0):
    with urllib.request.urlopen(AGENT + path, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def stats():
    try:
        return post_json({"cmd": "udpstats"}, timeout=3.0)
    except Exception as e:
        return {"err": str(e)}


SAMPLER_KEYS = ("rxPkts", "rxBytes", "rx48", "rx57", "rx189", "rx32", "rx33", "rx36",
                "rx83", "rxOther", "tcpPkts", "rxUnknown", "rxEagain", "rxPending",
                "rxErrOther", "rxLastLen", "udp", "cand", "calls")


def sampler(seconds=90):
    """独立线程：把 udpstats 打成时间轴（只看增量与转折，不解析业务）。"""
    t_end = time.time() + seconds
    i = 0
    while not STOP.is_set() and time.time() < t_end:
        i += 1
        s = stats()
        o = {k: s.get(k) for k in SAMPLER_KEYS if s.get(k) is not None}
        if s.get("err"):
            o["err"] = s["err"]
        rec("s", i=i, **o)
        time.sleep(0.15)


def peek(addr, n):
    try:
        return post_json({"cmd": "peek", "addr": hex(addr), "len": str(n)}, timeout=4.0).get("hex", "")
    except Exception as e:
        return "ERR:%s" % e


def qword(hexstr, i=0):
    try:
        b = bytes.fromhex(hexstr)
        if len(b) < (i + 1) * 8:
            return None
        return int.from_bytes(b[i * 8:(i + 1) * 8], "little")
    except Exception:
        return None


def u32le(hexstr):
    try:
        b = bytes.fromhex(hexstr)
        if len(b) < 4:
            return None
        return int.from_bytes(b[0:4], "little")
    except Exception:
        return None


def write_poke(port, tag, hexpay, count=1, interval_ms=0):
    with open(POKE, "w", encoding="utf-8") as f:
        json.dump({"tag": tag, "host": "127.0.0.1", "port": int(port),
                   "hex": hexpay, "count": count, "interval_ms": interval_ms}, f)


def read_tail(path, off):
    try:
        with open(path, "rb") as f:
            f.seek(off)
            b = f.read()
        return b.decode("utf-8", "replace"), off + len(b)
    except Exception:
        return "", off


def kcp_fields(kcp_addr):
    o = {}
    if not kcp_addr:
        return {"rcv_nxt": None}
    for fld in ("rcv_nxt", "snd_una", "snd_nxt"):
        try:
            o[fld] = post_json({"cmd": "getfield", "ns": "kcp2k", "name": "Kcp",
                                "field": fld, "obj": kcp_addr}, timeout=4.0).get("value")
        except Exception:
            o[fld] = None
    return o


def find_instance(ks_cls, want_conv=1):
    """scanmem(limit=4096) → 用 `peek(+0x140)==1`（conv 副本）筛真实例，避免 getfield 逐个试。"""
    try:
        sm = post_json({"cmd": "scanmem", "klass": ks_cls, "limit": 4096, "maxmb": 3072}, timeout=25.0)
    except Exception as e:
        rec("err", at="scanmem", e=str(e))
        return None
    hits = sm.get("hits") or []
    rec("scanmem", count=sm.get("count"), shown=len(hits))
    try:
        hits = sorted(hits, key=lambda h: int(h, 16), reverse=True)
    except Exception:
        pass
    for h in hits[:16]:
        if u32le(peek(int(h, 16) + 0x140, 4)) == want_conv:
            rec("instance_by_peek", addr=h, off140=peek(int(h, 16) + 0x140, 4))
            return h
    for h in hits[:8]:
        try:
            cv = post_json({"cmd": "getfield", "ns": "Lens.Framework.Managers", "name": "KcpSocket",
                            "field": "m_Conv", "obj": h}, timeout=4.0)
            if str(cv.get("value")) == str(want_conv):
                rec("instance_by_getfield", addr=h)
                return h
        except Exception:
            pass
    return None


def new_client_log():
    best = None
    try:
        for n in os.listdir(CLIENT_DIR):
            if not n.startswith("MJLog_"):
                continue
            p = os.path.join(CLIENT_DIR, n)
            m = os.path.getmtime(p)
            if m > T0 - 600 and (best is None or m > best[0]):
                best = (m, p)
    except Exception:
        return None
    return best[1] if best else None


def main():
    rec("start", gate_log=GATE_LOG, poke_kcp_len=len(bytes.fromhex(POKE_KCP)))
    gate_off = os.path.getsize(GATE_LOG) if os.path.exists(GATE_LOG) else 0

    # 1) agent 就绪
    dl = time.time() + 120
    info = None
    while time.time() < dl:
        try:
            info = get_json("/", timeout=1.5)
            break
        except Exception:
            time.sleep(0.5)
    if not info:
        rec("fail", why="agent_not_up")
        return
    rec("agent_up", pid=info.get("pid"), ga=info.get("game_assembly"),
        stats0={k: stats().get(k) for k in SAMPLER_KEYS})

    # 2) 引擎起来（MJLog + pagePlatformLogin）——引擎前 scan 会阻塞 agent HTTP
    dl = time.time() + 240
    logp = None
    while time.time() < dl:
        p = new_client_log()
        if p:
            try:
                with open(p, "rb") as f:
                    txt = f.read().decode("utf-8", "replace")
            except Exception:
                txt = ""
            if "pagePlatformLogin" in txt:
                logp = p
                rec("platform_login", path=logp)
                break
        time.sleep(1.0)
    if not logp:
        rec("fail", why="platform_login_timeout")
        return

    # 3) 采样线程先起（round 前就抓基线，rxPkts 应为 0）
    threading.Thread(target=sampler, args=(120,), daemon=True).start()

    # 4) klass
    ks_cls = None
    dl = time.time() + 120
    att = 0
    while time.time() < dl and not ks_cls:
        att += 1
        try:
            for it in post_json({"cmd": "scan", "keyword": "KcpSocket"}, timeout=45.0).get("items", []):
                if it.get("cls") == "Lens.Framework.Managers.KcpSocket":
                    ks_cls = it["ptr"]
        except Exception as e:
            rec("err", at="scan", attempt=att, e=str(e))
        if not ks_cls:
            time.sleep(2.0)
    rec("klass", kcp_socket=ks_cls, attempts=att)
    if not ks_cls:
        rec("fail", why="klass_missing")
        return

    # 5) 等 KCP 轮首包（conv=1 cmd=81），立刻 poke 48 B
    peer = None
    dl = time.time() + 300
    hb = time.time()
    while time.time() < dl:
        txt, gate_off = read_tail(GATE_LOG, gate_off)
        for line in txt.splitlines():
            if '"cmd": 81' in line and '"conv": 1' in line:
                try:
                    o = json.loads(line)
                    peer = o.get("peer")
                    rec("udp_first", peer=peer, t_gate=o.get("t"), n=o.get("n"), len=o.get("len"))
                except Exception:
                    pass
                if peer:
                    break
        if peer:
            break
        if time.time() - hb > 20:
            hb = time.time()
            rec("waiting_round")
        time.sleep(0.08)
    if not peer:
        rec("fail", why="no_udp_round")
        return
    port = int(peer.split(":")[1])

    write_poke(port, "k65-kcp48", POKE_KCP, count=1)
    rec("poke_kcp", port=port)

    # 6) 实例 + 门闩 + Kcp 字段（轮内）
    ks_addr = find_instance(ks_cls)
    if not ks_addr:
        rec("fail", why="socket_instance_missing")
        return
    a = int(ks_addr, 16)
    p68 = peek(a + 0x68, 16)
    p138 = peek(a + 0x138, 16)
    sock = qword(p68, 0)
    kcp_addr = qword(p138, 0)
    rec("latch", addr=ks_addr, off68=p68, off138=p138,
        socket=hex(sock) if sock else None, kcp=hex(kcp_addr) if kcp_addr else None,
        off_f0=peek(a + 0xF0, 8), off_140=peek(a + 0x140, 4))

    # 7) 轮内双读：Kcp.rcv_nxt / snd_una 与 udpstats.rxPkts 同轮
    t_end = time.time() + 5.0
    i = 0
    while time.time() < t_end:
        i += 1
        s = stats()
        o = {"i": i, "rxPkts": s.get("rxPkts"), "rx48": s.get("rx48"), "rx57": s.get("rx57"),
             "tcpPkts": s.get("tcpPkts"), "rxEagain": s.get("rxEagain"),
             "rxLastLen": s.get("rxLastLen")}
        o.update(kcp_fields(hex(kcp_addr) if kcp_addr else None))
        o["off68"] = peek(a + 0x68, 8)
        rec("sample", **o)
        time.sleep(0.2)

    # 8) 收口：终态 udpstats + gate 侧是否收到 cmd=82
    rec("stats_final", **{k: stats().get(k) for k in SAMPLER_KEYS})
    txt, _ = read_tail(GATE_LOG, 0)
    acks, pushes, poke_sent = [], [], 0
    for line in txt.splitlines():
        try:
            o = json.loads(line)
        except Exception:
            continue
        if o.get("ev") == "poke_sent":
            poke_sent += 1
        if o.get("ev") == "udp" and str(o.get("peer", "")).endswith(":%d" % port):
            (acks if o.get("cmd") == 82 else pushes).append(o.get("t"))
    rec("gate_side", peer_port=port, push_n=len(pushes), ack_n=len(acks),
        poke_sent=poke_sent, ack_t=acks[:5], push_tail=pushes[-3:])
    rec("done")


if __name__ == "__main__":
    try:
        main()
    finally:
        STOP.set()
        time.sleep(0.3)
        F.close()
