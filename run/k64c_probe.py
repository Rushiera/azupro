# -*- coding: utf-8 -*-
"""KCP 读路径定位探针 v3（todo #64 第三轮）。

修正 v2 的两个错：
 1) Kcp 实例不从 scanmem 猜，直接取 KcpSocket+0x138 首 qword（= m_Kcp，上轮实测一致）
 2) invoke 结果是纯文本（`OK method=.. ret=.. exc=..`），不是 JSON

本轮判据：
 P1 窗口内 KcpSocket+0x68 / +0x138（门闩）
 P2 Socket.get_Available（socket 缓冲有没有数据；poke 前后）
 P3 poke conv=1 cmd=81 **sn=0** len=16（客户端 rcv_nxt=0 起 → 读到即 0→1）
 P4 Kcp rcv_nxt / snd_una / snd_nxt 时间序列
 P5 gate 侧是否收到客户端回包（cmd=82 ACK）
输出 run/k64c_probe.jsonl
"""
import json
import os
import sys
import time
import urllib.request

AGENT = "http://127.0.0.1:18781"
RUN = os.path.dirname(os.path.abspath(__file__))
POKE = os.path.join(RUN, "gate_poke.json")
CLIENT_DIR = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\PersistentDataPath\Log"
GATE_LOG = os.path.join(RUN, "gate_k64.jsonl")
OUT = os.path.join(RUN, "k64c_probe.jsonl")

T0 = time.time()
F = open(OUT, "a", encoding="utf-8")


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


def agent_up():
    try:
        with urllib.request.urlopen(AGENT + "/", timeout=1.5) as r:
            return json.loads(r.read().decode("utf-8", "replace"))
    except Exception:
        return None


def newest_client_log():
    best = None
    try:
        for n in os.listdir(CLIENT_DIR):
            if not n.startswith("MJLog_"):
                continue
            p = os.path.join(CLIENT_DIR, n)
            m = os.path.getmtime(p)
            if best is None or m > best[0]:
                best = (m, p)
    except Exception:
        return None
    return best


def read_tail(path, off):
    try:
        with open(path, "rb") as f:
            f.seek(off)
            b = f.read()
        return b.decode("utf-8", "replace"), off + len(b)
    except Exception:
        return "", off


def write_poke(port, tag, hexpay, count=1, interval_ms=0):
    with open(POKE, "w", encoding="utf-8") as f:
        json.dump({"tag": tag, "host": "127.0.0.1", "port": int(port),
                   "hex": hexpay, "count": count, "interval_ms": interval_ms}, f)


POKE_HEX = ("0000000000000000" "01000000" "51" "00" "0001" "00200000"
            "00000000" "00000000" "10000000" "00000000000000000000000000000000")
# 同前缀但 sn=1（错位包：进 rcv_buf，不推进 rcv_nxt）
POKE_HEX_SN1 = ("0000000000000000" "01000000" "51" "00" "0001" "00200000"
                "01000000" "00000000" "10000000" "00000000000000000000000000000000")


def invoke(obj, ns, name, method, args=""):
    """返回 (ret 字符串, 原文)。结果槽是纯文本，需轮询到不是 running/idle。"""
    try:
        post_json({"cmd": "invoke", "ns": ns, "name": name, "method": method,
                   "args": args, "obj": obj}, timeout=4.0)
        for _ in range(25):
            time.sleep(0.05)
            o = post_json({"cmd": "invout"}, timeout=4.0)
            raw = o.get("raw") or ""
            if raw.startswith("OK ") or raw.startswith("ERR "):
                ret = None
                exc = None
                for tok in raw.split():
                    if tok.startswith("ret="):
                        ret = tok[4:]
                    elif tok.startswith("exc="):
                        exc = tok[4:]
                return {"ret": ret, "exc": exc, "raw": raw}
        return {"ret": None, "raw": "timeout"}
    except Exception as e:
        return {"ret": None, "raw": "http_err:%s" % e}


def main():
    rec("start", gate_log=GATE_LOG)
    dl = time.time() + 45
    info = None
    while time.time() < dl:
        info = agent_up()
        if info:
            break
        time.sleep(0.5)
    if not info:
        rec("fail", why="agent_not_up")
        return
    rec("agent_up", pid=info.get("pid"))

    dl = time.time() + 60
    logp = None
    while time.time() < dl:
        cand = newest_client_log()
        if cand and cand[0] > T0 - 5:
            logp = cand[1]
            break
        time.sleep(0.4)
    if not logp:
        rec("fail", why="client_log_missing")
        return
    rec("client_log", path=logp)

    dl = time.time() + 60
    ok = False
    while time.time() < dl:
        try:
            with open(logp, "rb") as f:
                txt = f.read().decode("utf-8", "replace")
        except Exception:
            txt = ""
        if "pagePlatformLogin" in txt:
            ok = True
            break
        time.sleep(0.4)
    rec("platform_login", ok=ok)
    if not ok:
        rec("fail", why="platform_login_timeout")
        return

    time.sleep(1.5)
    ks_cls = kcp_cls = None
    dl = time.time() + 45
    att = 0
    while time.time() < dl and not (ks_cls and kcp_cls):
        att += 1
        try:
            for it in post_json({"cmd": "scan", "keyword": "KcpSocket"}, timeout=8.0).get("items", []):
                if it.get("cls") == "Lens.Framework.Managers.KcpSocket":
                    ks_cls = it["ptr"]
            for it in post_json({"cmd": "scan", "keyword": "kcp2k.Kcp"}, timeout=8.0).get("items", []):
                if it.get("cls") == "kcp2k.Kcp":
                    kcp_cls = it["ptr"]
        except Exception as e:
            rec("err", at="scan", attempt=att, e=str(e))
        if ks_cls and kcp_cls:
            break
        if not agent_up():
            rec("fail", why="agent_died")
            return
        time.sleep(2.5)
    rec("klass", kcp_socket=ks_cls, kcp=kcp_cls, attempts=att)
    if not (ks_cls and kcp_cls):
        rec("fail", why="klass_missing")
        return

    off = os.path.getsize(GATE_LOG) if os.path.exists(GATE_LOG) else 0
    gate_off = off
    peer = None
    dl = time.time() + 240
    hb = 0
    while time.time() < dl:
        txt, off = read_tail(GATE_LOG, off)
        for line in txt.splitlines():
            if '"conv": 1' in line and '"ev": "udp"' in line:
                try:
                    peer = json.loads(line).get("peer")
                except Exception:
                    peer = None
                if peer:
                    rec("udp_first", peer=peer)
                    break
        if peer:
            break
        if time.time() - hb > 20:
            hb = time.time()
            rec("waiting_round")
        time.sleep(0.12)
    if not peer:
        rec("fail", why="no_udp_round")
        return
    port = int(peer.split(":")[1])

    # KcpSocket（m_Conv==1）
    ks_addr = None
    try:
        sm = post_json({"cmd": "scanmem", "klass": ks_cls, "limit": 4096, "maxmb": 3072}, timeout=6.0)
        for h in sm.get("hits", []):
            try:
                cv = post_json({"cmd": "getfield", "ns": "Lens.Framework.Managers", "name": "KcpSocket",
                                "field": "m_Conv", "obj": h})
                if str(cv.get("value")) == "1":
                    ks_addr = h
                    break
            except Exception:
                pass
    except Exception as e:
        rec("err", at="scanmem_ks", e=str(e))
    if not ks_addr:
        rec("fail", why="socket_instance_missing")
        return
    rec("socket_instance", addr=ks_addr)

    # 门闩 + 关联指针
    sock = None
    kcp_addr = None
    try:
        p68 = post_json({"cmd": "peek", "addr": hex(int(ks_addr, 16) + 0x68), "len": "16"}).get("hex", "")
        p138 = post_json({"cmd": "peek", "addr": hex(int(ks_addr, 16) + 0x138), "len": "16"}).get("hex", "")
        rec("latch0", off68=p68, off138=p138)
        if len(p68) >= 16:
            sock = hex(int.from_bytes(bytes.fromhex(p68[:16]), "little"))
        if len(p138) >= 16:
            kcp_addr = hex(int.from_bytes(bytes.fromhex(p138[:16]), "little"))
    except Exception as e:
        rec("err", at="peek_latch", e=str(e))
    rec("linked", socket=sock, kcp=kcp_addr)

    if kcp_addr:
        try:
            cv = post_json({"cmd": "getfield", "ns": "kcp2k", "name": "Kcp", "field": "conv", "obj": kcp_addr})
            rec("kcp_conv", value=cv.get("value"), addr=kcp_addr)
        except Exception as e:
            rec("err", at="kcp_conv", e=str(e))

    # 基线
    if sock:
        r = invoke(sock, "System.Net.Sockets", "Socket", "get_Available")
        rec("available_base", socket=sock, ret=r.get("ret"), raw=r.get("raw"))
    fields = {}
    for fld in ("rcv_nxt", "snd_una", "snd_nxt"):
        try:
            fields[fld] = post_json({"cmd": "getfield", "ns": "kcp2k", "name": "Kcp",
                                     "field": fld, "obj": kcp_addr}).get("value")
        except Exception:
            fields[fld] = None
    rec("kcp_base", **fields)

    # 先 poke sn=1（错位包，进 rcv_buf），再 poke sn=0（顺序包，应推进 rcv_nxt）
    write_poke(port, "k64c-sn1", POKE_HEX_SN1, count=1)
    rec("poke1_sn1", port=port)
    time.sleep(0.5)
    write_poke(port, "k64c-sn0", POKE_HEX, count=1)
    rec("poke2_sn0", port=port)

    t_end = time.time() + 5.5
    n = 0
    while time.time() < t_end:
        n += 1
        time.sleep(0.35)
        o = {"i": n}
        for fld in ("rcv_nxt", "snd_una", "snd_nxt"):
            try:
                o[fld] = post_json({"cmd": "getfield", "ns": "kcp2k", "name": "Kcp",
                                    "field": fld, "obj": kcp_addr}).get("value")
            except Exception:
                o[fld] = None
        if sock:
            r = invoke(sock, "System.Net.Sockets", "Socket", "get_Available")
            o["available"] = r.get("ret")
        try:
            o["off68"] = post_json({"cmd": "peek", "addr": hex(int(ks_addr, 16) + 0x68), "len": "16"}).get("hex")
        except Exception:
            pass
        rec("sample", **o)

    # gate 侧回包
    try:
        txt, _ = read_tail(GATE_LOG, gate_off)
        inb = []
        for line in txt.splitlines():
            if '"ev": "udp"' in line:
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                inb.append({"cmd": o.get("cmd"), "sn": o.get("sn"), "len": o.get("len"),
                            "t": o.get("t")})
        rec("gate_inbound", n=len(inb), last=inb[-6:])
    except Exception as e:
        rec("err", at="gate_inbound", e=str(e))
    rec("done")


if __name__ == "__main__":
    try:
        main()
    finally:
        F.close()
