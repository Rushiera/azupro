# -*- coding: utf-8 -*-
"""k155_watch：盯 gate 日志，把 #103/#105 四判据所需的回执逐条打出来（不碰进程/端口）。

用法：py-run workspace:azupro/raw/azupro/run/k155_watch.py <gate.jsonl> [timeoutSec=240] [sinceHH:MM:SS]
输出事件（有新记录才打印）：
  REQ | enter_game_req（reconnect / ntf_seq / crypto_version / device_grade / seq / push_seq）
  ACK | tcp_ack_sent（order / frames / seq/push 逐帧来自 sent）
  WM  | worldmap_sent / worldmap_empty / worldmap_skip
  MODE| scenemode_sent
  G9100 | gcm_open_ok msgId=9100 计数
退出：见到 ACK + (MODE 或 WM empty/skip) 后，再等第二次 ACK（reconnect 观察）最多 90 s；
      总超时返回 1，正常返回 0。
"""
import json
import sys
import time

path = sys.argv[1]
tmo = int(sys.argv[2]) if len(sys.argv) > 2 else 240
since = sys.argv[3] if len(sys.argv) > 3 else ""

seen = set()
reqs, acks, modes, wms = [], [], [], []
g9100 = 0
t0 = time.time()
phase2_from = None


def key(j):
    return (j.get("ev"), j.get("t"), j.get("peer"), j.get("msgId"), j.get("mode"))


try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

while time.time() - t0 < tmo:
    try:
        lines = open(path, encoding="utf-8", errors="replace").readlines()
    except OSError:
        lines = []
    for ln in lines:
        try:
            j = json.loads(ln)
        except Exception:
            continue
        t = str(j.get("t", ""))
        if since and t.split("T")[-1] < since:
            continue
        k = key(j)
        if k in seen:
            continue
        ev = j.get("ev")
        if ev == "enter_game_req":
            reqs.append(j)
            print("REQ | t=%s peer=%s reconnect=%s ntf_seq=%s cv=%s dg=%s seq=%s push=%s"
                  % (t.split("T")[-1], j.get("peer"), j.get("reconnect"), j.get("ntf_seq"),
                     j.get("crypto_version"), j.get("device_grade"), j.get("seq"), j.get("push_seq")))
        elif ev == "tcp_ack_sent":
            acks.append(j)
            sent = j.get("sent") or []
            sp = ",".join("%s:%s/%s" % (s.get("msgId"), s.get("seq"), s.get("pushSeq")) for s in sent)
            print("ACK | t=%s peer=%s order=%s frames=%s len=%s | seq/push=%s"
                  % (t.split("T")[-1], j.get("peer"), j.get("order"), j.get("frames"),
                     j.get("len"), sp))
        elif ev in ("worldmap_sent", "worldmap_empty", "worldmap_skip"):
            wms.append(j)
            print("WM  | t=%s ev=%s body_len=%s n_sent=%s"
                  % (t.split("T")[-1], ev, j.get("body_len"), j.get("n_sent")))
        elif ev == "scenemode_sent":
            modes.append(j)
            print("MODE| t=%s mode=%s body=%s len=%s"
                  % (t.split("T")[-1], j.get("mode"), j.get("body"), j.get("len")))
        elif ev == "gcm_open_ok" and j.get("msgId") == 9100:
            g9100 += 1
            print("G9100| t=%s (#%d body=%s)" % (t.split("T")[-1], g9100, j.get("body", "")[:64]))
        seen.add(k)
    if acks and (modes or any(w.get("ev") in ("worldmap_empty", "worldmap_skip") for w in wms)):
        if phase2_from is None:
            phase2_from = time.time()
        elif time.time() - phase2_from > 90 or len(acks) >= 2:
            break
    time.sleep(1.0)

print("== SUMMARY acks=%d reqs=%d modes=%s wm=%d g9100=%d elapsed=%.0fs"
      % (len(acks), len(reqs), [m.get("mode") for m in modes], len(wms), g9100, time.time() - t0))
for a in acks:
    print("   ack peer=%s reconnect=%s order=%s" %
          (a.get("peer"), next((r.get("reconnect") for r in reqs if r.get("peer") == a.get("peer")), "?"),
           a.get("order")))
ok = bool(acks)
sys.exit(0 if ok else 1)
