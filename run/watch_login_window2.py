# -*- coding: utf-8 -*-
"""等 gate 收到首个 UDP → 立刻盯 `m_LoginData != 0` 窗口 → invoke NetConnectSucCallback(true)（todo #62）。

为什么这么排：本轮实测「游戏未到托管层稳定前调 statics」也会伴随进程退出（与判例
2026-12-03_early-scan-crash 同族）。所以门禁改成**外部信号**——gate_server.jsonl 出现
新的 `"ev": "udp"` 才算「到 gate」，此前零 /cmd 调用。

窗口判据：`m_LoginData != 0` 且 `s_ServerToken == ""`（UDP 登录线正在推的那 5 s）。
结果落 `login_window.jsonl`；每次 invoke 都记 `exc`（0 = 未抛异常）。

用法：py-run watch_login_window2.py [total_sec=420] [udp_wait_sec=240] [interval_ms=150]
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

URL = "http://127.0.0.1:18781/cmd"
GATE = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\gate_server.jsonl"
LOG = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\login_window.jsonl"


def post(obj, timeout=3.0):
    data = json.dumps(obj).encode("utf-8")
    req = urllib.request.Request(URL, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def logrec(rec):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def parse_statics(txt):
    ld = None
    tok = None
    m = re.search(r'"m_LoginData"\s*:\s*"?([^",}\s]+)', txt)
    if not m:
        m = re.search(r'm_LoginData\s*[:=]\s*"?([^",}\s]+)', txt)
    if m:
        ld = m.group(1)
    m2 = re.search(r'"s_ServerToken"\s*:\s*"([^"]*)"', txt)
    if not m2:
        m2 = re.search(r's_ServerToken\s*[:=]\s*"([^"]*)"', txt)
    if m2:
        tok = m2.group(1)
    return ld, tok


def nonzero(v):
    if v is None:
        return False
    v = v.strip().strip('"')
    return v not in ("", "0", "0x0", "0x0000000000000000", "null", "None")


def wait_udp(limit_sec):
    """等 gate 日志出现新 udp 事件；返回 (ok, elapsed, line)。"""
    off = os.path.getsize(GATE) if os.path.exists(GATE) else 0
    t0 = time.time()
    buf = ""
    while time.time() - t0 < limit_sec:
        try:
            size = os.path.getsize(GATE)
        except OSError:
            size = off
        if size > off:
            with open(GATE, "r", encoding="utf-8", errors="replace") as f:
                f.seek(off)
                buf += f.read()
                off = f.tell()
            for ln in buf.splitlines():
                if '"ev": "udp"' in ln:
                    return True, time.time() - t0, ln[:400]
        time.sleep(0.25)
    return False, time.time() - t0, ""


def main() -> int:
    total = float(sys.argv[1]) if len(sys.argv) > 1 else 420.0
    udp_wait = float(sys.argv[2]) if len(sys.argv) > 2 else 240.0
    iv = float(sys.argv[3]) / 1000.0 if len(sys.argv) > 3 else 0.15
    t_start = time.time()

    ok, el, line = wait_udp(udp_wait)
    logrec({"t": round(time.time() - t_start, 2), "ev": "udp_gate", "ok": ok, "wait": round(el, 2), "line": line})
    print("UDP_GATE ok=%s wait=%.1fs" % (ok, el))
    if not ok:
        print("NO_UDP_GATE — 未到 gate，放弃（不调 /cmd）")
        return 2

    t0 = time.time()
    last = None
    hits = 0
    phase = "start"
    while time.time() - t0 < total:
        now = time.time() - t0
        try:
            txt = post({"cmd": "statics", "ns": "Lens.Gameplay.Login", "name": "LoginManager"})
        except urllib.error.URLError as e:
            if phase != "agent_down":
                phase = "agent_down"
                logrec({"t": round(now, 2), "ev": "agent_down", "err": str(e)})
                print("agent_down t=%.1f" % now)
            time.sleep(0.8)
            continue
        except Exception as e:  # noqa: BLE001
            logrec({"t": round(now, 2), "ev": "post_err", "err": repr(e)})
            time.sleep(0.3)
            continue

        ld, tok = parse_statics(txt)
        cur = (ld, tok)
        if phase != "polling":
            phase = "polling"
            logrec({"t": round(now, 2), "ev": "polling_start", "raw": txt[:1500]})
            print("polling_start t=%.1f raw=%s" % (now, txt[:300]))
        if cur != last:
            last = cur
            logrec({"t": round(now, 2), "ev": "statics_change", "m_LoginData": ld, "s_ServerToken": tok})
            print("t=%.1f m_LoginData=%s s_ServerToken=%r" % (now, ld, tok))

        if nonzero(ld) and (tok == "" or tok is None):
            hits += 1
            logrec({"t": round(now, 2), "ev": "window_hit", "seq": hits, "m_LoginData": ld, "s_ServerToken": tok})
            print("WINDOW_HIT seq=%d t=%.1f m_LoginData=%s" % (hits, now, ld))
            for k in range(3):
                try:
                    inv = post({"cmd": "invoke", "ns": "Lens.Gameplay.Login", "name": "LoginManager",
                                "method": "NetConnectSucCallback", "args": "true"})
                    logrec({"t": round(time.time() - t0, 2), "ev": "invoke", "seq": hits, "k": k, "resp": inv[:800]})
                    print("  invoke[%d] %s" % (k, inv[:200]))
                except Exception as e:  # noqa: BLE001
                    logrec({"t": round(time.time() - t0, 2), "ev": "invoke_err", "seq": hits, "k": k, "err": repr(e)})
                time.sleep(0.12)
                try:
                    out = post({"cmd": "invout"})
                    logrec({"t": round(time.time() - t0, 2), "ev": "invout", "seq": hits, "k": k, "resp": out[:800]})
                    print("  invout[%d] %s" % (k, out[:300]))
                except Exception as e:  # noqa: BLE001
                    logrec({"t": round(time.time() - t0, 2), "ev": "invout_err", "seq": hits, "k": k, "err": repr(e)})
                time.sleep(0.1)
            time.sleep(0.9)
            continue
        time.sleep(iv)

    logrec({"t": round(time.time() - t0, 2), "ev": "done", "hits": hits, "phase": phase})
    print("DONE hits=%d phase=%s elapsed=%.0fs" % (hits, phase, time.time() - t0))
    return 0 if hits else 1


if __name__ == "__main__":
    raise SystemExit(main())
