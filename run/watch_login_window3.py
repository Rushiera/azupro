# -*- coding: utf-8 -*-
"""等 gate 首包 UDP → 盯窗口 → invoke NetConnectSucCallback(true)（#62 第二步，探针 v3 版）。

与 v2 的差别：
1. 探针 dll v3 修了「单次 read 丢 body → unknown_cmd」，本脚本可短间隔连发；
2. 命中记录加 `m_KcpPreInGameTimeoutTimerId`（真窗口判据，`m_KcpPreInGameTimeoutSeconds` 断线后仍为 5）；
3. `max_hits` 上限（默认 3 次命中 = 最多 9 次 invoke），之后只记录不调用，防副作用叠加。

用法：py-run watch_login_window3.py [total_sec=300] [udp_wait_sec=240] [interval_ms=120] [max_hits=3]
结果：`login_window.jsonl`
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


def grab(txt, key):
    m = re.search(r'"%s"\s*:\s*"?([^",}\s]+)' % key, txt)
    if m:
        return m.group(1)
    m = re.search(r'%s\s*[:=]\s*"?([^",}\s]+)' % key, txt)
    return m.group(1) if m else None


def nonzero(v):
    if v is None:
        return False
    v = str(v).strip().strip('"')
    return v not in ("", "0", "0x0", "0x0000000000000000", "null", "None")


def wait_udp(limit_sec):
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
        time.sleep(0.2)
    return False, time.time() - t0, ""


def main() -> int:
    total = float(sys.argv[1]) if len(sys.argv) > 1 else 300.0
    udp_wait = float(sys.argv[2]) if len(sys.argv) > 2 else 240.0
    iv = float(sys.argv[3]) / 1000.0 if len(sys.argv) > 3 else 0.12
    max_hits = int(sys.argv[4]) if len(sys.argv) > 4 else 3
    t_start = time.time()

    ok, el, line = wait_udp(udp_wait)
    logrec({"t": round(time.time() - t_start, 2), "ev": "udp_gate", "ok": ok, "wait": round(el, 2), "line": line})
    print("UDP_GATE ok=%s wait=%.1fs" % (ok, el))
    if not ok:
        print("NO_UDP_GATE")
        return 2

    t0 = time.time()
    last = None
    hits = 0
    while time.time() - t0 < total:
        now = time.time() - t0
        try:
            txt = post({"cmd": "statics", "ns": "Lens.Gameplay.Login", "name": "LoginManager"})
        except urllib.error.URLError as e:
            logrec({"t": round(now, 2), "ev": "agent_down", "err": str(e)})
            time.sleep(0.8)
            continue
        except Exception as e:  # noqa: BLE001
            logrec({"t": round(now, 2), "ev": "post_err", "err": repr(e)})
            time.sleep(0.3)
            continue

        ld = grab(txt, "m_LoginData")
        tok = grab(txt, "s_ServerToken")
        timer = grab(txt, "m_KcpPreInGameTimeoutTimerId")
        secs = grab(txt, "m_KcpPreInGameTimeoutSeconds")
        cur = (ld, tok, timer, secs)
        if cur != last:
            last = cur
            logrec({"t": round(now, 2), "ev": "statics_change", "m_LoginData": ld, "s_ServerToken": tok,
                    "timerId": timer, "timeoutSecs": secs})
            print("t=%.1f ld=%s tok=%r timer=%s secs=%s" % (now, ld, tok, timer, secs))

        if nonzero(ld) and (tok == "" or tok is None):
            if hits >= max_hits:
                time.sleep(iv * 4)
                continue
            hits += 1
            logrec({"t": round(now, 2), "ev": "window_hit", "seq": hits, "m_LoginData": ld,
                    "s_ServerToken": tok, "timerId": timer, "timeoutSecs": secs})
            print("WINDOW_HIT seq=%d t=%.1f ld=%s timer=%s secs=%s" % (hits, now, ld, timer, secs))
            for k in range(3):
                try:
                    inv = post({"cmd": "invoke", "ns": "Lens.Gameplay.Login", "name": "LoginManager",
                                "method": "NetConnectSucCallback", "args": "true"})
                    logrec({"t": round(time.time() - t0, 2), "ev": "invoke", "seq": hits, "k": k, "resp": inv[:400]})
                    print("  invoke[%d] %s" % (k, inv[:160]))
                except Exception as e:  # noqa: BLE001
                    logrec({"t": round(time.time() - t0, 2), "ev": "invoke_err", "seq": hits, "k": k, "err": repr(e)})
                time.sleep(0.1)
                try:
                    out = post({"cmd": "invout"})
                    logrec({"t": round(time.time() - t0, 2), "ev": "invout", "seq": hits, "k": k, "resp": out[:400]})
                    print("  invout[%d] %s" % (k, out[:200]))
                except Exception as e:  # noqa: BLE001
                    logrec({"t": round(time.time() - t0, 2), "ev": "invout_err", "seq": hits, "k": k, "err": repr(e)})
                time.sleep(0.1)
            time.sleep(0.8)
            continue
        time.sleep(iv)

    logrec({"t": round(time.time() - t0, 2), "ev": "done", "hits": hits})
    print("DONE hits=%d elapsed=%.0fs" % (hits, time.time() - t0))
    return 0 if hits else 1


if __name__ == "__main__":
    raise SystemExit(main())
