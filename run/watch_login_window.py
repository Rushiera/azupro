# -*- coding: utf-8 -*-
"""盯 KCP 登录线 5 s 窗口并直呼 NetConnectSucCallback(true)（todo #62 直接接线实验）。

为什么：交接件 §③ 高优先级——合法窗口 = `m_LoginData != 0` 且 `s_ServerToken == ""`
（UDP 登录线正在推的那 5 s）。窗口极短，工具往返太慢，必须本机进程内轮询。

判据：命中窗口后每次调用写 `exc`（0 = 未抛异常 = 成功进入分支）；落 `login_window.jsonl`。

用法：py-run watch_login_window.py [duration_sec] [interval_ms]
安全：只调 statics / invoke / invout（到 gate 前 scan 会崩进程，见判例 2026-12-03_early-scan-crash）。
"""
import json
import re
import sys
import time
import urllib.error
import urllib.request

URL = "http://127.0.0.1:18781/cmd"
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
    m = re.search(r'm_LoginData"\s*:\s*"?([^"\s,}]+)', txt)
    if m:
        ld = m.group(1)
    else:
        m = re.search(r'm_LoginData\s*[:=]\s*"?([^"\s,}]+)', txt)
        if m:
            ld = m.group(1)
    m2 = re.search(r's_ServerToken"\s*:\s*"([^"]*)"', txt)
    if m2:
        tok = m2.group(1)
    else:
        m2 = re.search(r's_ServerToken\s*[:=]\s*"([^"]*)"', txt)
        if m2:
            tok = m2.group(1)
    return ld, tok


def nonzero(v):
    if v is None:
        return False
    v = v.strip().strip('"')
    return v not in ("", "0", "0x0", "0x0000000000000000", "null", "None")


def main() -> int:
    dur = float(sys.argv[1]) if len(sys.argv) > 1 else 420.0
    iv = float(sys.argv[2]) / 1000.0 if len(sys.argv) > 2 else 0.15
    t0 = time.time()
    phase = "wait_agent"
    last = None
    hits = 0
    while time.time() - t0 < dur:
        now = time.time() - t0
        try:
            txt = post({"cmd": "statics", "ns": "Lens.Gameplay.Login", "name": "LoginManager"})
        except urllib.error.URLError as e:
            if phase != "agent_down":
                phase = "agent_down"
                logrec({"t": round(now, 2), "ev": "agent_down", "err": str(e)})
                print("agent_down t=%.1f" % now)
            time.sleep(1.0)
            continue
        except Exception as e:  # noqa: BLE001
            logrec({"t": round(now, 2), "ev": "post_err", "err": repr(e)})
            time.sleep(0.3)
            continue

        ld, tok = parse_statics(txt)
        cur = (ld, tok)
        if phase != "polling":
            phase = "polling"
            logrec({"t": round(now, 2), "ev": "polling_start", "raw": txt[:1200]})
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
                    logrec({"t": round(time.time() - t0, 2), "ev": "invoke", "seq": hits, "k": k, "resp": inv[:600]})
                    print("  invoke[%d] %s" % (k, inv[:200]))
                except Exception as e:  # noqa: BLE001
                    logrec({"t": round(time.time() - t0, 2), "ev": "invoke_err", "seq": hits, "k": k, "err": repr(e)})
                time.sleep(0.12)
                try:
                    out = post({"cmd": "invout"})
                    logrec({"t": round(time.time() - t0, 2), "ev": "invout", "seq": hits, "k": k, "resp": out[:600]})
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
