# -*- coding: utf-8 -*-
"""KCP 收包字节数级观测探针（todo #65，本猫独立轮）。

判据（一轮 KCP 窗口后同轮对读）：
  rxPkts >= 1 且 rcv_nxt > 0  → 字节到了 socket、被读走、也进了 Kcp.Input（正常）
  rxPkts >= 1 且 rcv_nxt == 0 → 到了 socket 被读走，但没喂进 Kcp（读到即丢 / 上游判定丢）
  rxPkts == 0（tcpPkts > 0）  → 未到该进程任何 UDP socket（钩子活着，排除假 0）
  rxPkts == 0（tcpPkts == 0） → 观测面失效，结论作废

相对 k65_probe（v5）：
  P1 gate 换成正式 gate_server.py（--reply-token --gcm-echo --udp-login）：有 5014 握手 +
     ACK + SCLogin(1001) 三段回包，条件与 #54 主线一致
  P2 采样线程持续覆盖整轮（含 5014 之后），主线程只在拿到实例后做 Kcp 双读
  P3 判据写成三态判定并落到 `verdict` 事件

输出 run/k65e_probe.jsonl（append）
"""
import json
import os
import threading
import time
import urllib.request

AGENT = "http://127.0.0.1:18781"
RUN = os.path.dirname(os.path.abspath(__file__))
POKE = os.path.join(RUN, "gate_poke.json")
GATE_LOG = os.path.join(RUN, "gate_k65e.jsonl")
OUT = os.path.join(RUN, "k65e_probe.jsonl")
CLIENT_DIR = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\PersistentDataPath\Log"

T0 = time.time()
F = open(OUT, "a", encoding="utf-8")
LOCK = threading.Lock()
STOP = threading.Event()

POKE_KCP = ("0000000000000000" "01000000" "51" "00" "0100" "00200000"
            "00000000" "00000000" "10000000" "4142434445464748494a4b4c4d4e4f50")

SAMPLER_KEYS = ("rxPkts", "rxBytes", "rx48", "rx57", "rx189", "rx32", "rx33", "rx36",
                "rx83", "rxOther", "tcpPkts", "rxUnknown", "rxEagain", "rxPending",
                "rxErrOther", "rxFromNull", "rxLastLen", "udp", "fromGate", "cand", "calls")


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


def sampler(seconds=150):
    t_end = time.time() + seconds
    i = 0
    while not STOP.is_set() and time.time() < t_end:
        i += 1
        s = stats()
        o = {k: s.get(k) for k in SAMPLER_KEYS if s.get(k) is not None}
        if s.get("err"):
            o["err"] = s["err"]
        rec("s", i=i, **o)
        time.sleep(0.12)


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
            if m > T0 - 900 and (best is None or m > best[0]):
                best = (m, p)
    except Exception:
        return None
    return best[1] if best else None


def main():
    rec("start", gate_log=GATE_LOG, utc=T0)
    gate_off0 = os.path.getsize(GATE_LOG) if os.path.exists(GATE_LOG) else 0
    rec("gate_offset", off=gate_off0)

    # 1) agent 就绪（新进程注入面）
    dl = time.time() + 420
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

    # 2) 引擎起来：新 MJLog 含 pagePlatformLogin（引擎前 scan 会阻塞 agent HTTP）
    dl = time.time() + 420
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

    # 3) 采样线程先起
    threading.Thread(target=sampler, args=(180,), daemon=True).start()

    # 4) klass
    ks_cls = None
    dl = time.time() + 150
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

    # 5) 等 KCP 轮首包（conv=1 cmd=81）
    peer = None
    dl = time.time() + 420
    hb = time.time()
    while time.time() < dl:
        txt, _ = read_tail(GATE_LOG, gate_off0)
        for line in txt.splitlines():
            if '"ev": "udp"' in line and '"cmd": 81' in line and '"conv": 1' in line:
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

    # 6) 实例 + 门闩 + Kcp 基线
    ks_addr = find_instance(ks_cls)
    kcp_addr = None
    a = None
    if ks_addr:
        a = int(ks_addr, 16)
        p68 = peek(a + 0x68, 16)
        p138 = peek(a + 0x138, 16)
        sock = qword(p68, 0)
        kcp_addr = qword(p138, 0)
        rec("latch", addr=ks_addr, off68=p68, off138=p138,
            socket=hex(sock) if sock else None, kcp=hex(kcp_addr) if kcp_addr else None,
            off_f0=peek(a + 0xF0, 8), off_140=peek(a + 0x140, 4))
        rec("kcp_base", **kcp_fields(hex(kcp_addr) if kcp_addr else None))
    else:
        rec("fail", why="socket_instance_missing")

    # 7) 主动 poke 48 B（同一个 32001 socket 发出；gate_server 的 poke_watch）
    write_poke(port, "k65e-kcp48", POKE_KCP, count=1)
    rec("poke_kcp", port=port)

    # 8) 轮内双读：Kcp 字段 + udpstats（同轮同线程交错）
    t_end = time.time() + 12.0
    i = 0
    while time.time() < t_end:
        i += 1
        s = stats()
        o = {"i": i, "rxPkts": s.get("rxPkts"), "rxBytes": s.get("rxBytes"),
             "rx48": s.get("rx48"), "rx57": s.get("rx57"), "rx83": s.get("rx83"),
             "rx189": s.get("rx189"), "tcpPkts": s.get("tcpPkts"),
             "rxFromNull": s.get("rxFromNull"), "rxUnknown": s.get("rxUnknown"),
             "rxEagain": s.get("rxEagain"), "rxLastLen": s.get("rxLastLen")}
        if kcp_addr:
            o.update(kcp_fields(hex(kcp_addr)))
        if a:
            o["off68"] = peek(a + 0x68, 8)
        rec("sample", **o)
        time.sleep(0.25)

    # 9) 收口
    fin = stats()
    rec("stats_final", **{k: fin.get(k) for k in SAMPLER_KEYS})
    txt, _ = read_tail(GATE_LOG, gate_off0)
    ev = {"udp": 0, "ack_sent": 0, "udp_login_reply": 0, "poke_sent": 0, "tcp_data": 0,
          "tcp_ack_sent": 0, "key_derived": 0, "cmd82": 0, "udp_peer": 0}
    snap = None
    for line in txt.splitlines():
        try:
            o = json.loads(line)
        except Exception:
            continue
        e = o.get("ev")
        if e == "udp_snapshot" and snap is None:
            snap = {"peer_rows": o.get("peer_rows"), "file": o.get("file"), "t": o.get("t")}
        if e == "udp":
            ev["udp"] += 1
            if str(o.get("peer", "")).endswith(":%d" % port):
                ev["udp_peer"] += 1
                if o.get("cmd") == 82:
                    ev["cmd82"] += 1
        elif e in ev:
            ev[e] += 1
    rec("gate_side", peer_port=port, snapshot=snap, **ev)

    rx = fin.get("rxPkts") or 0
    tcp = fin.get("tcpPkts") or 0
    last_rcv = None
    for line in open(OUT, "r", encoding="utf-8"):
        try:
            o = json.loads(line)
        except Exception:
            continue
        if o.get("ev") == "sample" and o.get("rcv_nxt") is not None:
            last_rcv = o.get("rcv_nxt")
    if tcp == 0:
        verdict = "inconclusive_hook_dead"
    elif rx > 0:
        verdict = "arrived_and_read" if (last_rcv or 0) > 0 else "read_then_dropped"
    else:
        verdict = "never_reached_socket"
    rec("verdict", rxPkts=rx, tcpPkts=tcp, rcv_nxt=last_rcv, verdict=verdict)
    rec("done")
    STOP.set()


if __name__ == "__main__":
    try:
        main()
    finally:
        F.close()
