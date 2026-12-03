# -*- coding: utf-8 -*-
"""KCP 读路径定位探针 v2（todo #64 第二轮）。

第一轮结论（k64_probe.jsonl 20:04 轮）：
- KcpSocket 实例 m_Conv=1；窗口内 +0x68 / +0x138 均非 0（门闩开）
- 客户端 snd_nxt=1 / snd_una=0（gate 的 ACK 未被消费）、rcv_nxt=0
- gate poke 3 发已发；客户端无任何回包（无 cmd=82 ACK）
→ 未分离「包未到 socket」vs「到了没读」

本轮判据链（全部在窗口内采样）：
  P1 socket ptr = peek(KcpSocket+0x68) 首 qword
  P2 invoke Socket.get_Available(obj=socket) → 0 / >0（socket 缓冲有没有数据）
  P3 poke（conv=1 cmd=81 sn=0 len=16）→ KCP 接受则会 rcv_nxt 0→1；未读则不动
  P4 invoke Thread.get_IsAlive(obj=m_workerTask) → 收包线程是否在跑
  P5 Kcp 实例 nrcv_buf / rcv_nxt / snd_una 时间序列
输出 run/k64b_probe.jsonl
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
OUT = os.path.join(RUN, "k64b_probe.jsonl")
for _i, _a in enumerate(sys.argv):
    if _a == "--gate-log" and _i + 1 < len(sys.argv):
        GATE_LOG = os.path.abspath(sys.argv[_i + 1])
    if _a == "--out" and _i + 1 < len(sys.argv):
        OUT = os.path.abspath(sys.argv[_i + 1])

T0 = time.time()
F = open(OUT, "a", encoding="utf-8")


def rec(ev, **kw):
    o = {"ev": ev, "t": round(time.time() - T0, 3), "wall": time.strftime("%H:%M:%S")}
    o.update(kw)
    F.write(json.dumps(o, ensure_ascii=False) + "\n")
    F.flush()


def post(obj, timeout=3.0):
    data = json.dumps(obj).encode("utf-8")
    req = urllib.request.Request(AGENT + "/cmd", data=data,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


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


# sn=0 的 KCP PUSH：客户端 rcv_nxt 从 0 起 → 读到就接受 → rcv_nxt 变 1
POKE_HEX = ("0000000000000000" "01000000" "51" "00" "0001" "00200000"
            "00000000" "00000000" "10000000" "00000000000000000000000000000000")


def invoke(obj, ns, name, method, args=""):
    try:
        r = post({"cmd": "invoke", "ns": ns, "name": name, "method": method,
                  "args": args, "obj": obj}, timeout=4.0)
        if not r.get("ok"):
            return {"err": r.get("error")}
        for _ in range(10):
            time.sleep(0.06)
            o = post({"cmd": "invout"}, timeout=4.0)
            if o.get("ok") and ("ret_type" in o or "exc" in o):
                return o
        return {"err": "invout_timeout"}
    except Exception as e:
        return {"err": str(e)}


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
    rec("agent_up", pid=info.get("pid"), uptime_ms=info.get("uptime_ms"))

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
            for it in post({"cmd": "scan", "keyword": "KcpSocket"}, timeout=8.0).get("items", []):
                if it.get("cls") == "Lens.Framework.Managers.KcpSocket":
                    ks_cls = it["ptr"]
            for it in post({"cmd": "scan", "keyword": "kcp2k.Kcp"}, timeout=8.0).get("items", []):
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
    peer = None
    dl = time.time() + 70
    while time.time() < dl:
        txt, off = read_tail(GATE_LOG, off)
        for line in txt.splitlines():
            line = line.strip()
            if not line.startswith("{"):
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            if o.get("ev") == "udp" and o.get("conv") == 1:
                peer = o.get("peer")
                rec("udp_first", peer=peer, ts=o.get("t"))
                break
        if peer:
            break
        time.sleep(0.12)
    if not peer:
        rec("fail", why="no_udp_round")
        return
    port = int(peer.split(":")[1])

    # 找 KcpSocket（m_Conv==1）与 socket 指针
    sock = None
    ks_addr = None
    kcp_addr = None
    try:
        sm = post({"cmd": "scanmem", "klass": kcp_cls, "limit": 4096, "maxmb": 3072}, timeout=6.0)
        hits = sm.get("hits", [])
        for h in hits[-6:]:
            try:
                cv = post({"cmd": "getfield", "ns": "kcp2k", "name": "Kcp", "field": "conv", "obj": h})
                if str(cv.get("value")) == "1":
                    kcp_addr = h
                    rec("kcp_found", addr=h)
                    break
            except Exception:
                pass
    except Exception as e:
        rec("err", at="scanmem_kcp", e=str(e))

    try:
        sm = post({"cmd": "scanmem", "klass": ks_cls, "limit": 4096, "maxmb": 3072}, timeout=6.0)
        for h in sm.get("hits", []):
            try:
                cv = post({"cmd": "getfield", "ns": "Lens.Framework.Managers", "name": "KcpSocket",
                           "field": "m_Conv", "obj": h})
                if str(cv.get("value")) == "1":
                    ks_addr = h
                    break
            except Exception:
                pass
    except Exception as e:
        rec("err", at="scanmem_ks", e=str(e))

    if ks_addr:
        rec("socket_instance", addr=ks_addr)
        try:
            p68 = post({"cmd": "peek", "addr": hex(int(ks_addr, 16) + 0x68), "len": "16"})
            hx = p68.get("hex", "")
            if len(hx) >= 16:
                sock = hex(int.from_bytes(bytes.fromhex(hx[:16]), "little"))
            rec("latch0", off68=p68.get("hex"), socket=sock,
                off138=post({"cmd": "peek", "addr": hex(int(ks_addr, 16) + 0x138),
                             "len": "16"}).get("hex"))
        except Exception as e:
            rec("err", at="peek68", e=str(e))
        # worker 线程
        try:
            th = post({"cmd": "getfield", "ns": "Lens.Framework.Managers", "name": "KcpSocket",
                       "field": "m_workerTask", "obj": ks_addr})
            rec("worker_task", value=th.get("value"))
            if th.get("value") and th.get("value") not in ("0x0", "0"):
                r = invoke(th["value"], "System.Threading", "Thread", "get_IsAlive")
                rec("worker_alive", **{k: r.get(k) for k in ("ret", "ret_type", "exc", "err")})
        except Exception as e:
            rec("err", at="worker", e=str(e))

    # socket 缓冲基线
    avail0 = None
    if sock:
        r = invoke(sock, "System.Net.Sockets", "Socket", "get_Available")
        avail0 = r.get("ret")
        rec("available_base", socket=sock, ret=avail0, ret_type=r.get("ret_type"), exc=r.get("exc"))

    write_poke(port, "k64c", POKE_HEX, count=1, interval_ms=0)
    rec("poke_written", port=port, sn=0)

    t_end = time.time() + 6.0
    n = 0
    last_kcp = 0.0
    while time.time() < t_end:
        n += 1
        time.sleep(0.15)
        if sock:
            r = invoke(sock, "System.Net.Sockets", "Socket", "get_Available")
            rec("available", i=n, ret=r.get("ret"), exc=r.get("exc"), err=r.get("err"))
        if kcp_addr and time.time() - last_kcp > 0.5:
            last_kcp = time.time()
            o = {"i": n}
            for fld in ("rcv_nxt", "snd_una", "snd_nxt", "nrcv_buf", "nsnd_buf"):
                try:
                    o[fld] = post({"cmd": "getfield", "ns": "kcp2k", "name": "Kcp",
                                   "field": fld, "obj": kcp_addr}).get("value")
                except Exception:
                    o[fld] = None
            rec("kcp_fields", **o)
        if ks_addr and n % 6 == 0:
            try:
                rec("latch", i=n,
                    off68=post({"cmd": "peek", "addr": hex(int(ks_addr, 16) + 0x68), "len": "16"}).get("hex"),
                    off138=post({"cmd": "peek", "addr": hex(int(ks_addr, 16) + 0x138), "len": "16"}).get("hex"))
            except Exception:
                pass
    rec("done")


if __name__ == "__main__":
    try:
        main()
    finally:
        F.close()
