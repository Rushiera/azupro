# -*- coding: utf-8 -*-
"""KCP 客户端接收链探针 v6（todo #66）。

判据（一轮窗口后，同轮四读）：
 ① get_Available（obj = KcpSocket+0x68 的 .NET Socket）与 udpstats.rxPkts 同轮：
    available > 0 → 缓冲里有数据未读；available == 0 且 rxPkts 有增量 → 已读走
 ② rxFromNull / rxPkts 同步分桶（RX_FROM_NULL 复验，v7 记账口径）
 ③ get_LocalEndPoint / get_RemoteEndPoint → IPEndPoint.ToString()（与 netstat 对账）
 ④ 窗口内 / 窗口后向 peer 端口发 1 B → 是否 ICMP 10054（端口可寻址 / socket 生命周期）
配套：Kcp.rcv_nxt / snd_una（字段读存疑，仅旁证）；gate 侧 push/ack 计数。

用法：
  py-run run/k66_probe.py [--gate-log run/gate_k66.jsonl] [--poke]
  - 用自己的闸（gate_kcp_probe.py --log run/gate_k66.jsonl）时加 --poke；
  - 借并行会话的闸（run/gate_k64g.jsonl）时不加 --poke（闸不带 poke_loop 也可）。
输出 run/k66_probe.jsonl（append）
"""
import argparse
import json
import os
import socket
import threading
import time
import urllib.request

AGENT = "http://127.0.0.1:18781"
RUN = os.path.dirname(os.path.abspath(__file__))
POKE = os.path.join(RUN, "gate_poke.json")
CLIENT_DIR = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\PersistentDataPath\Log"
OUT = os.path.join(RUN, "k66_probe.jsonl")

POKE_KCP = ("0000000000000000" "01000000" "51" "00" "0100" "00200000"
            "00000000" "00000000" "10000000" "4142434445464748494a4b4c4d4e4f50")
# 8 零前缀 + conv1 + cmd81(frg0,wnd256,ts8192,sn0,una0,len16) + 16 B 明文载荷 → 段长 48 B

T0 = time.time()
LOCK = threading.Lock()
STOP = threading.Event()
F = open(OUT, "a", encoding="utf-8")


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


SAMPLER_KEYS = ("rxPkts", "rxBytes", "rxFromNull", "rx48", "rx57", "rx189", "rx32", "rx33",
                "rx36", "rx83", "rxOther", "tcpPkts", "rxUnknown", "rxEagain", "rxPending",
                "rxErrOther", "rxLastLen", "udp", "cand", "calls")


def sampler(seconds=180):
    """独立线程：把 udpstats 打成时间轴（0.12 s），主线程被 scan/getfield 拖慢也不丢证据。"""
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


def invoke(obj, ns, name, method, args="", timeout=5.0):
    """invoke + 轮询 invout，返回 dict（含 ret / ret_type / exc）。"""
    try:
        post_json({"cmd": "invoke", "ns": ns, "name": name, "method": method,
                   "args": args, "obj": obj}, timeout=timeout)
        for _ in range(30):
            time.sleep(0.04)
            o = post_json({"cmd": "invout"}, timeout=4.0)
            raw = o.get("raw") or ""
            if raw.startswith("OK ") or raw.startswith("ERR ") or raw.startswith("BAD"):
                d = {"raw": raw}
                for tok in raw.split():
                    if "=" in tok:
                        k, _, v = tok.partition("=")
                        d[k] = v
                return d
        return {"raw": "timeout"}
    except Exception as e:
        return {"raw": "http_err:%s" % e}


def read_cs_string(ptr):
    """读 .NET string：+0x10 length(int32) / +0x14 UTF-16 chars。"""
    try:
        a = int(str(ptr), 16)
    except Exception:
        return None
    n = u32le(peek(a + 0x10, 4))
    if not n or n > 400:
        return None
    h = peek(a + 0x14, n * 2)
    try:
        return bytes.fromhex(h).decode("utf-16-le", "replace")
    except Exception:
        return None


def read_identity(sock_hex):
    """③ 端点 + ① Available：obj = Socket 实例。"""
    o = {}
    if not sock_hex:
        return o
    for m in ("get_LocalEndPoint", "get_RemoteEndPoint", "get_Handle"):
        r = invoke(sock_hex, "System.Net.Sockets", "Socket", m)
        o[m] = {"ret": r.get("ret"), "ret_type": r.get("ret_type"), "exc": r.get("exc")}
        p = str(r.get("ret") or "")
        if p.startswith("0x"):
            try:
                if int(p, 16) > 0x10000:
                    t = invoke(p, "System.Net", "IPEndPoint", "ToString")
                    o[m]["tostr_ptr"] = t.get("ret")
                    s = read_cs_string(t.get("ret") or "")
                    if s:
                        o[m]["tostr"] = s
            except Exception:
                pass
    a = invoke(sock_hex, "System.Net.Sockets", "Socket", "get_Available")
    o["available"] = a.get("ret")
    return o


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
    """scanmem(limit=4096) → peek(+0x140)==1（conv 副本）筛真实例。"""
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
        p140 = peek(int(h, 16) + 0x140, 4)
        if u32le(p140) == want_conv:
            rec("instance_by_peek", addr=h, off140=p140)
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


def icmp_probe(port):
    """④ 向 peer 端口发 1 B（独立 socket）：窗口内应无 ICMP；窗口后若 ICMP 10054 = socket 已关。"""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.settimeout(1.5)
    try:
        s.connect(("127.0.0.1", int(port)))
        s.send(b"\x69")
        try:
            d = s.recv(64)
            return {"recv_len": len(d)}
        except ConnectionResetError as e:
            return {"icmp_10054": str(e)}
        except socket.timeout:
            return {"timeout": True}
        except OSError as e:
            return {"winerror": getattr(e, "winerror", None), "err": str(e)}
    finally:
        s.close()


def new_client_log(before):
    """优先“启动快照之后新出现”的 MJLog；无新文件时退回「创建于 T0-300 s 内且 mtime 最新」
    （探针晚于游戏启动时，日志已在快照里——本轮 22:31 轮即此情形）。"""
    best_new = None
    best_recent = None
    try:
        names = [n for n in os.listdir(CLIENT_DIR) if n.startswith("MJLog_")]
    except Exception:
        return None
    for n in names:
        p = os.path.join(CLIENT_DIR, n)
        try:
            m = os.path.getmtime(p)
            c = os.path.getctime(p)
        except Exception:
            continue
        if n not in before and (best_new is None or m > best_new[0]):
            best_new = (m, p)
        if c > T0 - 300 and (best_recent is None or m > best_recent[0]):
            best_recent = (m, p)
    if best_new:
        return best_new[1]
    return best_recent[1] if best_recent else None


def gate_round(gate_log, gate_off, want_after=0.0):
    """读 gate 日志新行，返回首个 conv=1 cmd=81 的 (peer, line_obj) 或 None。"""
    txt, gate_off = read_tail(gate_log, gate_off)
    for line in txt.splitlines():
        if '"cmd": 81' in line and '"conv": 1' in line:
            try:
                o = json.loads(line)
            except Exception:
                continue
            return o.get("peer"), o, gate_off
    return None, None, gate_off


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gate-log", default=os.path.join(RUN, "gate_k66.jsonl"))
    ap.add_argument("--poke", action="store_true")
    args = ap.parse_args()
    gate_log = args.gate_log
    if not os.path.isabs(gate_log):
        gate_log = os.path.join(RUN, gate_log)

    rec("start", gate_log=gate_log, poke=args.poke,
        poke_kcp_len=len(bytes.fromhex(POKE_KCP)))
    gate_off = os.path.getsize(gate_log) if os.path.exists(gate_log) else 0

    # 0) client log 快照（只认之后新出现的文件）
    try:
        before = set(os.listdir(CLIENT_DIR))
    except Exception:
        before = set()

    # 1) agent 就绪
    dl = time.time() + 180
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

    # 2) 新 MJLog + pagePlatformLogin
    dl = time.time() + 300
    logp = None
    while time.time() < dl:
        p = new_client_log(before)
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

    # 3) 采样线程先起（窗口前抓基线）
    threading.Thread(target=sampler, args=(200,), daemon=True).start()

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

    # 5) 等窗口：rxPkts 增量为主（不依赖 gate 日志——闸可能是别的进程/别的日志），gate 首包为辅
    peer = None
    nline = None
    rp_hit = False
    base = (stats().get("rxPkts") or 0)
    rec("window_base", rxPkts=base)
    dl = time.time() + 300
    hb = time.time()
    while time.time() < dl:
        rp = (stats().get("rxPkts") or 0)
        if rp > base:
            rp_hit = True
            rec("window_by_rxpkts", base=base, now=rp)
            break
        peer, nline, gate_off = gate_round(gate_log, gate_off)
        if peer:
            rec("udp_first", peer=peer, t_gate=(nline or {}).get("t"),
                n=(nline or {}).get("len"), sn=(nline or {}).get("sn"))
            break
        if time.time() - hb > 20:
            hb = time.time()
            rec("waiting_round")
        time.sleep(0.06)
    if not peer and not rp_hit:
        rec("fail", why="no_udp_round")
        return
    port = None
    if peer:
        try:
            port = int(str(peer).split(":")[1])
        except Exception:
            port = None

    if args.poke and port:
        write_poke(port, "k66-kcp48", POKE_KCP, count=1)
        rec("poke_kcp", port=port)

    # 6) 实例 + 门闩（轮内）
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

    # 7) ③ 端点身份 + ① available 基线（与 rxPkts 同刻）
    ident = read_identity(hex(sock) if sock else None)
    s_now = stats()
    rec("identity", rxPkts=s_now.get("rxPkts"), rxFromNull=s_now.get("rxFromNull"), **ident)
    if not port:
        le = (ident.get("get_LocalEndPoint") or {}).get("tostr") or ""
        if ":" in le:
            try:
                port = int(le.rsplit(":", 1)[1])
                rec("port_from_endpoint", port=port, endpoint=le)
            except Exception:
                port = None

    # 8) 轮内持续采样：available / rxPkts / rcv_nxt 同刻
    t_end = time.time() + 6.0
    i = 0
    while time.time() < t_end:
        i += 1
        s = stats()
        o = {"i": i, "rxPkts": s.get("rxPkts"), "rxFromNull": s.get("rxFromNull"),
             "rx48": s.get("rx48"), "rx83": s.get("rx83"), "rx57": s.get("rx57"),
             "tcpPkts": s.get("tcpPkts"), "rxEagain": s.get("rxEagain"),
             "rxLastLen": s.get("rxLastLen"), "rxBytes": s.get("rxBytes")}
        if sock:
            o["available"] = invoke(hex(sock), "System.Net.Sockets", "Socket", "get_Available",
                                    timeout=3.0).get("ret")
        o.update(kcp_fields(hex(kcp_addr) if kcp_addr else None))
        rec("sample", **o)
        time.sleep(0.25)

    # 9) ④ 窗口内 1 B（期望：无 ICMP、rxPkts +1）
    if port:
        s0 = stats()
        icmp_in = icmp_probe(port)
        time.sleep(0.4)
        s1 = stats()
        rec("icmp_in_window", port=port, **icmp_in,
            rxPkts_delta=(s1.get("rxPkts") or 0) - (s0.get("rxPkts") or 0),
            rxFromNull_delta=(s1.get("rxFromNull") or 0) - (s0.get("rxFromNull") or 0),
            rxLastLen=s1.get("rxLastLen"))
    else:
        rec("icmp_in_window", skipped="no_port")

    # 10) 收口：终态 + gate 侧 push/ack
    rec("stats_final", **{k: stats().get(k) for k in SAMPLER_KEYS})
    txt, _ = read_tail(gate_log, 0)
    acks, pushes, poke_sent = [], [], 0
    for line in txt.splitlines():
        try:
            o = json.loads(line)
        except Exception:
            continue
        if o.get("ev") == "poke_sent":
            poke_sent += 1
        if o.get("ev") == "udp" and port and str(o.get("peer", "")).endswith(":%d" % port):
            (acks if o.get("cmd") == 82 else pushes).append(o.get("t"))
    rec("gate_side", peer_port=port, push_n=len(pushes), ack_n=len(acks),
        poke_sent=poke_sent, push_tail=pushes[-3:])

    # 11) ④ 窗口后 1 B（socket 已关 → 期望 ICMP 10054）
    time.sleep(1.5)
    if port:
        rec("icmp_after_window", port=port, **icmp_probe(port))
    else:
        rec("icmp_after_window", skipped="no_port")
    rec("done")


if __name__ == "__main__":
    try:
        main()
    finally:
        STOP.set()
        time.sleep(0.3)
        F.close()
