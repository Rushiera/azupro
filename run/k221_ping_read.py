"""读客户端心跳缓存（MainHeartPingCache）——判 UI 999 ms 是否已修。

判据（§㉚③ 顺位 3）：
  - gate 侧：`gcm_sent{msgId:503}` 的 len > 49（有体）
  - 客户端侧：`GetLastPing()` / `GetAveragePing()` ≈ 1–5 ms（不再是 1.7e9 级）

用法：py-run workspace:azupro/raw/azupro/run/k221_ping_read.py [--tag <标签>]
输出：run/k221_<tag>.json
"""
import json
import os
import sys
import time
import urllib.request

AGENT = "http://127.0.0.1:18781/cmd"
RUN = os.path.dirname(os.path.abspath(__file__))
NS = "Azur.Gameplay.Core.Net"
CLS = "MainHeartPingCache"

TAG = time.strftime("%H%M%S")
argv = sys.argv[1:]
if "--tag" in argv and argv.index("--tag") + 1 < len(argv):
    TAG = argv[argv.index("--tag") + 1]


def post(body, timeout=10.0):
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(AGENT, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read().decode("utf-8", "replace")
    try:
        return json.loads(raw)
    except Exception:
        return {"ok": False, "raw": raw}


def _sig(obj):
    try:
        return json.dumps(obj, sort_keys=True, ensure_ascii=False)
    except Exception:
        return str(obj)


def invocation(ns, name, method, obj=0, args="", wait_s=15.0, settle=1.5):
    try:
        prev = post({"cmd": "invout"}, timeout=8.0)
    except Exception:
        prev = None
    prev_s = _sig(prev)
    body = {"cmd": "invoke", "ns": ns, "name": name, "method": method, "args": args}
    if obj:
        body["obj"] = hex(obj) if isinstance(obj, int) else obj
    post(body, timeout=20.0)
    t0 = time.time()
    last = None
    while time.time() - t0 < wait_s:
        try:
            r = post({"cmd": "invout"}, timeout=8.0)
        except Exception:
            time.sleep(0.2)
            continue
        last = r
        if r.get("method") == method:
            if _sig(r) != prev_s or time.time() - t0 > settle:
                return r
        st = str(r.get("state", ""))
        if st not in ("running", "idle", ""):
            return r
        time.sleep(0.2)
    return last or {"ok": False, "error": "timeout"}


def main():
    out = {"t": time.strftime("%Y-%m-%d %H:%M:%S"), "class": f"{NS}.{CLS}"}

    st = post({"cmd": "statics", "ns": NS, "name": CLS}, timeout=15.0)
    out["statics"] = st
    inst = None
    for k, v in (st.get("values") or {}).items() if isinstance(st.get("values"), dict) else []:
        if k == "_instance":
            inst = v
    if not inst and isinstance(st.get("_instance"), str):
        inst = st.get("_instance")
    out["instance_raw"] = inst

    for m in ("GetLastPing", "GetAveragePing", "GetMinPing", "GetMaxPing", "get_Count"):
        r = invocation(NS, CLS, m)
        out[m] = r
        print(f"[{m}] {json.dumps(r, ensure_ascii=False)[:300]}")

    path = os.path.join(RUN, f"k221_{TAG}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("out=" + path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
