# -*- coding: utf-8 -*-
"""KCP 接收门闩判定探针（todo #64）。

自动化序列（窗口只有 5 s，靠脚本压时延）：
  A 等注入面 18781 上线
  B 等客户端日志出现 pagePlatformLogin（此时 Assembly-CSharp 已加载 → scan 安全）
  C scan 取 KcpSocket / kcp2k.Kcp klass 指针（本进程地址，每进程变化）
  D 轮询 gate 日志，等首个 conv=1 的 udp 事件（= KCP 登录线开始）
  E 窗口内：
      scanmem(KcpSocket klass) → 候选实例 → getfield m_Conv 过滤 ==1
      peek 实例 +0x68(16B) / +0x138(16B) / 首 0x140 全量
      写 gate_poke.json 向客户端 KCP 端口发 48 B（8 零前缀 + KCP PUSH sn=1）
      连采 udpstats（cand / candKcp / len*）
      scanmem(Kcp klass) → 末位孤立命中 → conv/snd_una/rcv_nxt/snd_nxt
输出：run/k64_probe.jsonl（每行一个事件，带 ts）
用法：python k64_probe.py [--gate-log <path>] [--out <path>]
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
OUT = os.path.join(RUN, "k64_probe.jsonl")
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


def write_poke(port, tag, hexpay, count=3, interval_ms=100):
    with open(POKE, "w", encoding="utf-8") as f:
        json.dump({"tag": tag, "host": "127.0.0.1", "port": int(port),
                   "hex": hexpay, "count": count, "interval_ms": interval_ms}, f)


# 48 B：8 B UdpSignature(0) + 24 B KCP 头(conv=1, cmd=81 PUSH, wnd=256, ts=0x2000, sn=1, una=0, len=16) + 16 B 载荷
POKE_HEX = ("0000000000000000" "01000000" "51" "00" "0001" "00200000"
            "01000000" "00000000" "10000000" "00000000000000000000000000000000")


def main():
    rec("start", gate_log=GATE_LOG)

    # A 等注入面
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
    rec("agent_up", pid=info.get("pid"), ga=info.get("game_assembly"), uptime_ms=info.get("uptime_ms"))

    # B 等 client log + pagePlatformLogin（只认本轮新起的日志：mtime > T0 - 5）
    dl = time.time() + 60
    logp = None
    while time.time() < dl:
        cand = newest_client_log()
        if cand and cand[0] > T0 - 5:
            logp = cand[1]
            break
        time.sleep(0.5)
    if not logp:
        rec("fail", why="client_log_missing")
        return
    rec("client_log", path=logp)
    dl = time.time() + 60
    saw_platform = False
    while time.time() < dl:
        try:
            with open(logp, "rb") as f:
                txt = f.read().decode("utf-8", "replace")
        except Exception:
            txt = ""
        if "pagePlatformLogin" in txt:
            saw_platform = True
            break
        time.sleep(0.5)
    rec("platform_login", ok=saw_platform)
    if not saw_platform:
        rec("fail", why="platform_login_timeout")
        return

    # C klass 指针（重试：早期 scan 会阻塞/挂死，等到 pagePlatformLogin 之后再扫）
    time.sleep(1.5)
    ks_cls = None
    kcp_cls = None
    dl = time.time() + 45
    attempt = 0
    while time.time() < dl and not (ks_cls and kcp_cls):
        attempt += 1
        try:
            r = post({"cmd": "scan", "keyword": "KcpSocket"}, timeout=8.0)
            for it in r.get("items", []):
                if it.get("cls") == "Lens.Framework.Managers.KcpSocket":
                    ks_cls = it["ptr"]
        except Exception as e:
            rec("err", at="scan_KcpSocket", attempt=attempt, e=str(e))
        try:
            r = post({"cmd": "scan", "keyword": "kcp2k.Kcp"}, timeout=8.0)
            for it in r.get("items", []):
                if it.get("cls") == "kcp2k.Kcp":
                    kcp_cls = it["ptr"]
        except Exception as e:
            rec("err", at="scan_Kcp", attempt=attempt, e=str(e))
        if ks_cls and kcp_cls:
            break
        if not agent_up():
            rec("fail", why="agent_died_before_scan")
            return
        time.sleep(2.5)
    rec("klass", kcp_socket=ks_cls, kcp=kcp_cls, attempts=attempt)
    if not ks_cls or not kcp_cls:
        rec("fail", why="klass_missing")
        return

    # D 等 gate 首个 conv=1 udp 事件
    off = os.path.getsize(GATE_LOG) if os.path.exists(GATE_LOG) else 0
    rec("gate_log_tail_start", off=off)
    dl = time.time() + 60
    peer = None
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
                rec("udp_first", peer=peer, ts=o.get("t"), sn=o.get("sn"))
                break
        if peer:
            break
        time.sleep(0.15)
    if not peer:
        rec("fail", why="no_udp_round")
        return
    port = int(peer.split(":")[1])

    # E 窗口内采样
    base = None
    try:
        base = post({"cmd": "udpstats"})
        rec("udpstats_base", **base)
    except Exception as e:
        rec("err", at="udpstats_base", e=str(e))

    write_poke(port, "k64b", POKE_HEX, count=3, interval_ms=100)
    rec("poke_written", port=port)

    # 采样 5 s：udpstats 每 200 ms；scanmem+peek 每 800 ms
    t_end = time.time() + 5.0
    n = 0
    last_scan = 0.0
    while time.time() < t_end:
        n += 1
        try:
            st = post({"cmd": "udpstats"})
            rec("udpstats", i=n, **{k: st.get(k) for k in
                                   ("calls", "udp", "fromGate", "cand", "candKcp",
                                    "len36", "len189", "lenOther", "lastLen")})
        except Exception as e:
            rec("err", at="udpstats", e=str(e))
        if time.time() - last_scan > 0.8:
            last_scan = time.time()
            try:
                sm = post({"cmd": "scanmem", "klass": ks_cls, "limit": 4096, "maxmb": 3072}, timeout=6.0)
                hits = sm.get("hits", [])
                rec("scanmem_kcpsocket", count=sm.get("count"), hits=hits[:12])
                for h in hits:
                    try:
                        cf = post({"cmd": "getfield", "ns": "Lens.Framework.Managers",
                                   "name": "KcpSocket", "field": "m_Conv", "obj": h})
                        v = cf.get("value")
                    except Exception:
                        v = None
                    if str(v) == "1":
                        rec("socket_found", addr=h, m_Conv=v)
                        try:
                            p68 = post({"cmd": "peek", "addr": hex(int(h, 16) + 0x68), "len": "16"})
                            p138 = post({"cmd": "peek", "addr": hex(int(h, 16) + 0x138), "len": "16"})
                            full = post({"cmd": "peek", "addr": h, "len": "0x140"})
                            rec("latch", addr=h, off68=p68.get("hex"), off138=p138.get("hex"))
                            rec("mem_head", addr=h, hex=full.get("hex"))
                        except Exception as e:
                            rec("err", at="peek_latch", e=str(e))
            except Exception as e:
                rec("err", at="scanmem_kcpsocket", e=str(e))
        time.sleep(0.2)

    # 收口：Kcp 实例读数
    try:
        sm = post({"cmd": "scanmem", "klass": kcp_cls, "limit": 4096, "maxmb": 3072}, timeout=6.0)
        hits = sm.get("hits", [])
        rec("scanmem_kcp", count=sm.get("count"), tail=hits[-4:])
        for h in hits[-6:]:
            try:
                cv = post({"cmd": "getfield", "ns": "kcp2k", "name": "Kcp", "field": "conv", "obj": h})
                if str(cv.get("value")) != "1":
                    continue
                out = {"addr": h}
                for fld in ("snd_una", "snd_nxt", "rcv_nxt", "state"):
                    try:
                        out[fld] = post({"cmd": "getfield", "ns": "kcp2k", "name": "Kcp",
                                         "field": fld, "obj": h}).get("value")
                    except Exception:
                        out[fld] = None
                rec("kcp_instance", **out)
            except Exception as e:
                rec("err", at="kcp_field", e=str(e))
    except Exception as e:
        rec("err", at="scanmem_kcp", e=str(e))

    try:
        st = post({"cmd": "udpstats"})
        rec("udpstats_end", **st)
    except Exception:
        pass
    rec("done")


if __name__ == "__main__":
    try:
        main()
    finally:
        F.close()
