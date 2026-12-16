# -*- coding: utf-8 -*-
"""k213_netstatus_sample：客户端连接状态机采样（10 s 重连归因用，只读）。

位点（2026-12-09 静态确认）：
  NetManager.get_GameConnectStatus → EGameConnectStatus（None=2 / InGame=4 / StartReconnect=8 /
      StartSimpleReconnect=16 / StartFullReconnect=32 / Reconnecting=64 /
      SimpleReconnected=128 / FullReconnected=256 / ReconnectFailure=512）
  NetManager.get_IsReconnecting → bool
  NetManager 静态常量：TcpSocketTimeout=10(s) · EnableKcp=false · EnableHeartReconnect=false · s_MaskTime=10

做法：串行 invoke + invout（同一方法连调会串位 ⇒ 每次校验 header 里的 method 名），
      boxed 值取 hdr 的 +16..+20（enum int32 / bool）。
判据：若 status 在 10 s 边界出现 StartReconnect(8)/Reconnecting(64)/FullReconnected(256) 序列
      ⇒ 断连由客户端状态机主动发起；若全程 InGame(4) 而连接仍断 ⇒ 断在更下层（TcpSocket/OS）。

用法：py-run workspace:azupro/raw/azupro/run/k213_netstatus_sample.py [--seconds 30] [--interval 0.5]
产物：run/k213_<ts>.jsonl
"""
import json
import re
import sys
import time
import urllib.request

BASE = "http://127.0.0.1:18781/cmd"
NAMES = {2: "None", 4: "InGame", 8: "StartReconnect", 16: "StartSimpleReconnect",
         32: "StartFullReconnect", 64: "Reconnecting", 128: "SimpleReconnected",
         256: "FullReconnected", 512: "ReconnectFailure"}


def post(obj, timeout=5):
    data = json.dumps(obj).encode("utf-8")
    req = urllib.request.Request(BASE, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def boxed_int(hdr):
    """hdr 是 32 字节 hex；invout 的 boxed 返回值在字节 8..12（前 8 B 是状态头）。"""
    if not hdr or len(hdr) < 24:
        return None
    try:
        return int.from_bytes(bytes.fromhex(hdr[16:24]), "little", signed=True)
    except Exception:
        return None


def call(method, ns="Azur.Gameplay.Core.Net", name="NetManager", tries=12):
    try:
        post({"cmd": "invoke", "ns": ns, "name": name, "method": method, "args": ""})
    except Exception as e:
        return {"err": "invoke:%s" % e}
    for _ in range(tries):
        time.sleep(0.02)
        try:
            txt = post({"cmd": "invout"})
        except Exception as e:
            return {"err": "invout:%s" % e}
        if ("method=%s " % method) in txt:
            # invout 的回执是纯文本：OK method=... argc=... ret=0x... exc=0x0 hdr=<hex>
            m = re.search(r"hdr=([0-9a-fA-F]+)", txt)
            e = re.search(r"exc=(\S+)", txt)
            return {"raw": txt, "hdr": m.group(1) if m else None, "exc": e.group(1) if e else None}
    return {"err": "no_result:%s" % method, "raw": txt[:200]}


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    secs, iv = 30.0, 0.5
    for i, a in enumerate(sys.argv):
        if a == "--seconds" and i + 1 < len(sys.argv):
            secs = float(sys.argv[i + 1])
        if a == "--interval" and i + 1 < len(sys.argv):
            iv = float(sys.argv[i + 1])

    tag = time.strftime("%H%M%S")
    out = "D:\\Mau\\WorkSpace\\azupro\\raw\\azupro\\run\\k213_%s.jsonl" % tag
    t0 = time.time()
    n = 0
    with open(out, "w", encoding="utf-8") as fh:
        while time.time() - t0 < secs:
            rec = {"el": round(time.time() - t0, 2)}
            s = call("get_GameConnectStatus")
            v = boxed_int(s.get("hdr") or "")
            rec["status"] = v
            rec["status_name"] = NAMES.get(v, "?%s" % v)
            rec["status_exc"] = s.get("exc")
            r = call("get_IsReconnecting")
            b = boxed_int(r.get("hdr") or "")
            rec["is_reconnecting"] = (b == 1) if b is not None else None
            rec["reconn_exc"] = r.get("exc")
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fh.flush()
            n += 1
            print("%6.2fs  %-20s reconn=%s" % (rec["el"], rec["status_name"], rec["is_reconnecting"]))
            time.sleep(max(0.0, iv))
    print("--- samples=%d out=%s" % (n, out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
