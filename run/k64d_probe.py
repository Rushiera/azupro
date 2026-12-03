# -*- coding: utf-8 -*-
"""KCP 读路径定位探针 v4（todo #64 第四轮）。

相对 v3 的三处增量（对应 §⑥ 未分离点）：
 P1 门闩：KcpSocket+0x68(Socket) / +0x138(Kcp) 是否非 0 —— 0 = 门闩关（读路径不启动）
 P2 身份：对 +0x68 的 Socket 实例取 LocalEndPoint/RemoteEndPoint/Available/Handle
          —— 证明「我读的 Socket」就是 netstat 里 0.0.0.0:<peer> → 127.0.0.1:32001 那只
 P3 对照：同窗先 udptest(32099) + gate poke 3 B → udpstats.fromGate 增量
          —— 证明「同一时刻、同一源端口 32001」的 UDP 能到本进程
 P4 主判据：48 B KCP push（8 零前缀 + conv1 + cmd81 + sn0 + len16）打到客户端 KCP 端口
          → Available / rcv_nxt 是否变化 + gate 侧是否收到 cmd=82 ACK
 P5 区分：再打 3 B 裸包到同一端口 → Available 是否变（区分「全丢」与「只丢 KCP 形包」）

输出 run/k64d_probe.jsonl
"""
import json
import os
import re
import struct
import sys
import time
import urllib.request

AGENT = "http://127.0.0.1:18781"
RUN = os.path.dirname(os.path.abspath(__file__))
POKE = os.path.join(RUN, "gate_poke.json")
GATE_LOG = os.path.join(RUN, "gate_k64e.jsonl")
OUT = os.path.join(RUN, "k64e_probe.jsonl")
CLIENT_DIR = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\PersistentDataPath\Log"

T0 = time.time()
F = open(OUT, "a", encoding="utf-8")

POKE_KCP = ("0000000000000000" "01000000" "51" "00" "0100" "00200000"
            "00000000" "00000000" "10000000" "4142434445464748494a4b4c4d4e4f50")
# 8 零前缀 + conv1 + cmd81(frg0,wnd256,ts8192,sn0,una0,len16) + 16 B 明文载荷


def rec(ev, **kw):
    o = {"ev": ev, "t": round(time.time() - T0, 3), "wall": time.strftime("%H:%M:%S")}
    o.update(kw)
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


def invoke(obj, ns, name, method, args=""):
    try:
        post_json({"cmd": "invoke", "ns": ns, "name": name, "method": method,
                   "args": args, "obj": obj}, timeout=4.0)
        for _ in range(25):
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


def peek(addr, n):
    try:
        return post_json({"cmd": "peek", "addr": hex(addr), "len": str(n)}).get("hex", "")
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
    for fld in ("rcv_nxt", "snd_una", "snd_nxt", "conv"):
        try:
            o[fld] = post_json({"cmd": "getfield", "ns": "kcp2k", "name": "Kcp",
                                "field": fld, "obj": kcp_addr}).get("value")
        except Exception:
            o[fld] = None
    return o


def find_instance(ks_cls, want_conv="1"):
    """scanmem(limit=4096) → m_Conv==1 的 KcpSocket 实例。返回地址或 None。"""
    try:
        sm = post_json({"cmd": "scanmem", "klass": ks_cls, "limit": 4096, "maxmb": 3072}, timeout=20.0)
    except Exception as e:
        rec("err", at="scanmem", e=str(e))
        return None
    hits = sm.get("hits") or []
    rec("scanmem", count=sm.get("count"), shown=len(hits))
    try:
        hits = sorted(hits, key=lambda h: int(h, 16), reverse=True)
    except Exception:
        pass
    for h in hits[:24]:
        try:
            cv = post_json({"cmd": "getfield", "ns": "Lens.Framework.Managers", "name": "KcpSocket",
                            "field": "m_Conv", "obj": h}, timeout=4.0)
            if str(cv.get("value")) == want_conv:
                return h
        except Exception:
            pass
    return None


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
    rec("agent_up", pid=info.get("pid"), ga=info.get("game_assembly"))

    # 1b) 等引擎起来（MJLog + pagePlatformLogin）——引擎前 agent 的 scan 会超时
    dl = time.time() + 240
    logp = None
    while time.time() < dl:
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
            best = None
        if best:
            try:
                with open(best[1], "rb") as f:
                    txt = f.read().decode("utf-8", "replace")
            except Exception:
                txt = ""
            if "pagePlatformLogin" in txt:
                logp = best[1]
                rec("platform_login", path=logp)
                break
        time.sleep(1.0)
    if not logp:
        rec("fail", why="platform_login_timeout")
        return

    # 2) klass
    ks_cls = kcp_cls = None
    dl = time.time() + 120
    att = 0
    while time.time() < dl and not (ks_cls and kcp_cls):
        att += 1
        try:
            for it in post_json({"cmd": "scan", "keyword": "KcpSocket"}, timeout=45.0).get("items", []):
                if it.get("cls") == "Lens.Framework.Managers.KcpSocket":
                    ks_cls = it["ptr"]
            for it in post_json({"cmd": "scan", "keyword": "kcp2k.Kcp"}, timeout=45.0).get("items", []):
                if it.get("cls") == "kcp2k.Kcp":
                    kcp_cls = it["ptr"]
        except Exception as e:
            rec("err", at="scan", attempt=att, e=str(e))
        if ks_cls and kcp_cls:
            break
        time.sleep(2.0)
    rec("klass", kcp_socket=ks_cls, kcp=kcp_cls, attempts=att)
    if not ks_cls:
        rec("fail", why="klass_missing")
        return

    # 3) 等 KCP 轮首包（conv=1 cmd=81）
    peer = None
    dl = time.time() + 300
    hb = 0
    while time.time() < dl:
        txt, gate_off = read_tail(GATE_LOG, gate_off)
        for line in txt.splitlines():
            if '"cmd": 81' in line and '"conv": 1' in line:
                try:
                    peer = json.loads(line).get("peer")
                except Exception:
                    peer = None
                if peer:
                    try:
                        _o = json.loads(line)
                        rec("udp_first", peer=peer, ts=_o.get("t"), sn=_o.get("sn"), len=_o.get("len"))
                    except Exception:
                        rec("udp_first", peer=peer)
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

    # 4) 实例 + 门闩（轮内立即读）
    ks_addr = find_instance(ks_cls)
    if not ks_addr:
        rec("fail", why="socket_instance_missing")
        return
    rec("socket_instance", addr=ks_addr)
    a = int(ks_addr, 16)
    p68 = peek(a + 0x68, 16)
    p138 = peek(a + 0x138, 16)
    p_f0 = peek(a + 0xF0, 8)
    p_140 = peek(a + 0x140, 4)
    sock = qword(p68, 0)
    buf = qword(p68, 1)
    kcp_addr = qword(p138, 0)
    rec("latch", off68=p68, off138=p138, off_f0=p_f0, off_140=p_140,
        socket=hex(sock) if sock else None, second68=hex(buf) if buf else None,
        kcp=hex(kcp_addr) if kcp_addr else None,
        gate_open=bool(sock and kcp_addr))

    # 5) 身份 + 基线（同一 Socket 实例）
    ident = {}
    if sock:
        s = hex(sock)
        for m in ("get_LocalEndPoint", "get_RemoteEndPoint", "get_Handle"):
            r = invoke(s, "System.Net.Sockets", "Socket", m)
            ident[m] = {"ret": r.get("ret"), "ret_type": r.get("ret_type"), "exc": r.get("exc")}
            if r.get("ret") and str(r.get("ret", "")).startswith("0x"):
                t = invoke(r["ret"], "System.Net", "IPEndPoint", "ToString")
                ident[m]["tostr"] = t.get("ret")
                if not t.get("ret"):
                    t2 = invoke(r["ret"], "System", "Object", "ToString")
                    ident[m]["tostr2"] = t2.get("ret")
        ident["available"] = invoke(s, "System.Net.Sockets", "Socket", "get_Available").get("ret")
    rec("identity", **ident)
    rec("kcp_base", **kcp_fields(hex(kcp_addr) if kcp_addr else "0x0"))

    # 6) 同窗对照：udptest + 3 B poke
    ctrl = {}
    try:
        ctrl["udptest"] = post_json({"cmd": "udptest", "port": "32099"}, timeout=6.0)
    except Exception as e:
        ctrl["udptest"] = str(e)
    try:
        ctrl["stats0"] = post_json({"cmd": "udpstats"}, timeout=6.0)
    except Exception as e:
        ctrl["stats0"] = str(e)
    write_poke(32099, "k64d-ctrl32099", "c0ffee", count=2, interval_ms=80)
    rec("ctrl_poke", port=32099, udptest=ctrl.get("udptest"), stats0=ctrl.get("stats0"))
    time.sleep(0.5)
    try:
        rec("ctrl_stats", stats=post_json({"cmd": "udpstats"}, timeout=6.0))
    except Exception as e:
        rec("err", at="ctrl_stats", e=str(e))

    # 7) 主判据：48 B KCP push 到客户端 KCP 端口
    write_poke(port, "k64d-kcp48", POKE_KCP, count=1)
    rec("poke_kcp", port=port)
    t_end = time.time() + 4.2
    i = 0
    while time.time() < t_end:
        i += 1
        time.sleep(0.12)
        o = {"i": i}
        o.update(kcp_fields(hex(kcp_addr) if kcp_addr else "0x0"))
        if sock:
            o["available"] = invoke(hex(sock), "System.Net.Sockets", "Socket", "get_Available").get("ret")
        o["off68"] = peek(a + 0x68, 8)
        rec("sample", **o)

    # 8) 区分：3 B 裸包到同一 KCP 端口
    write_poke(port, "k64d-raw3", "c0ffee", count=2, interval_ms=80)
    rec("poke_raw3", port=port)
    for i in range(6):
        time.sleep(0.2)
        o = {"i": i + 1}
        if sock:
            o["available"] = invoke(hex(sock), "System.Net.Sockets", "Socket", "get_Available").get("ret")
        o.update(kcp_fields(hex(kcp_addr) if kcp_addr else "0x0"))
        rec("sample_raw3", **o)

    # 9) gate 侧：是否收到客户端 ACK（cmd=82）
    txt, _ = read_tail(GATE_LOG, 0)
    acks, pushes = [], []
    for line in txt.splitlines():
        try:
            o = json.loads(line)
        except Exception:
            continue
        if o.get("ev") == "udp" and o.get("peer", "").endswith(":%d" % port):
            (acks if o.get("cmd") == 82 else pushes).append(o.get("t"))
        if o.get("ev") == "udp_unknown" and o.get("peer", "").endswith(":%d" % port):
            pushes.append("unknown@" + str(o.get("t")))
    rec("gate_side", peer_port=port, push_n=len(pushes), ack_n=len(acks),
        ack_t=acks[:5], push_tail=pushes[-3:])
    rec("done")


if __name__ == "__main__":
    try:
        main()
    finally:
        F.close()
