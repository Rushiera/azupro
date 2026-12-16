# -*- coding: utf-8 -*-
"""k203_gate_timeline：gate 日志连接时间线 + 9100/9853 计数（顺位 3「重连是否重推 9853」的机器判据）。

回答的问题：
  ① 一次进程里客户端开了几条 TCP 连接、每条多久（60 s 重连是否真发生）
  ② 每条连接里客户端有没有再发 9100（CSEnterWorldMap）——**9853 的推送时机就是 9100**，
     若重连后不发 9100，则 `--task-sync-every` 永远没有第二个触发点（判据在客户端，不在 gate）
  ③ gate 这一轮推了几次 9853（`task_sync_sent` 的 `n_sent` 序列 / `why`）
  ④ 每连接的帧序列（ack frames）与 worldmap 发送/跳过事件

用法：
  py-run workspace:azupro/raw/azupro/run/k203_gate_timeline.py <gate日志> [--json]
判据：
  - `connections >= 2` 且 `conns_with_9100 >= 2` → 重连会重发 9100 ⇒ `--task-sync-every` 才有第二个触发点
  - `conns_with_9100 == 1` → 重连不重发 9100 ⇒ 9853 重推要换时机（5001 响应链尾部），顺位 3 的编排要改
"""
import collections
import json
import os
import sys
import time


def parse_t(s):
    try:
        return time.mktime(time.strptime(s[:19], "%Y-%m-%dT%H:%M:%S"))
    except Exception:
        return None


def resolve(p):
    """路径解析：绝对路径 → 受控根前缀（只认本脚本用得到的两个根）→ 脚本同目录相对名。
    判例：`py-run` 的 argv 是裸字符串，脚本不解析 `<根id>:` 前缀 → 直接 open 会 OSError:22。"""
    import re
    if os.path.exists(p):
        return p
    m = re.match(r"^([A-Za-z_]+):(.*)$", p)
    if m and not re.match(r"^[A-Za-z]:[\\/]", p):
        roots = {"workspace": r"D:\Mau\WorkSpace", "ccbp": r"D:\Mau\CatCatBigParty"}
        base = roots.get(m.group(1))
        if base:
            cand = os.path.join(base, m.group(2).replace("/", os.sep))
            if os.path.exists(cand):
                return cand
    cand = os.path.join(os.path.dirname(os.path.abspath(__file__)), p)
    return cand if os.path.exists(cand) else p


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    if len(sys.argv) < 2:
        print("usage: k203_gate_timeline.py <gate_log.jsonl> [--json]")
        return 2
    path = resolve(sys.argv[1])
    as_json = "--json" in sys.argv

    conns = collections.OrderedDict()   # peer -> dict
    flags = {}
    task_sync_ev = []
    other = collections.Counter()
    t0 = t1 = None

    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                e = json.loads(line)
            except Exception:
                other["bad_json"] += 1
                continue
            ev = e.get("ev")
            t = e.get("t") or ""
            ts = parse_t(t)
            if ts:
                t0 = ts if t0 is None else min(t0, ts)
                t1 = ts if t1 is None else max(t1, ts)
            if ev == "listen":
                flags = {k: e.get(k) for k in ("tcp", "udp", "ack_only", "reply_token", "gcm_echo",
                                               "worldmap", "wm_five", "wm_body_file", "wm_mode_seq",
                                               "wm_keep", "account") if k in e}
                for k in ("task_sync",):
                    if k in e:
                        flags[k] = e[k]
                continue
            peer = e.get("peer")
            if ev == "task_sync_sent" or ev == "task_sync_fail":
                task_sync_ev.append({"ev": ev, "t": t, "peer": peer, "n_sent": e.get("n_sent"),
                                     "why": e.get("why"), "len": e.get("len"),
                                     "body_len": e.get("body_len"),
                                     "body_sha256": e.get("body_sha256", "")[:12],
                                     "err": e.get("err")})
                continue
            if not peer:
                other[ev] += 1
                continue
            c = conns.get(peer)
            if c is None:
                c = conns[peer] = {"peer": peer, "accept": t, "close": None,
                                   "msgIds": collections.Counter(), "frames": [],
                                   "worldmap_sent": 0, "worldmap_skip": 0,
                                   "task_sync_in_conn": 0,
                                   "gcm_sent": 0, "enter_game": [], "gcm_fail": 0}
            if ev == "tcp_accept":
                c["accept"] = t
            elif ev in ("tcp_eof", "tcp_closed"):
                c["close"] = t
            elif ev == "tcp_data":
                mid = e.get("msgId")
                c["msgIds"][str(mid)] += 1
            elif ev == "tcp_ack_sent":
                c["frames"].append({"t": t, "frames": e.get("frames"), "len": e.get("len")})
            elif ev == "worldmap_sent":
                c["worldmap_sent"] += 1
            elif ev == "worldmap_skip":
                c["worldmap_skip"] += 1
            elif ev == "gcm_open_ok":
                c["msgIds"][str(e.get("msgId"))] += 1
            elif ev == "gcm_open_fail":
                c["gcm_fail"] += 1
            elif ev == "gcm_sent":
                c["gcm_sent"] += 1
            elif ev == "enter_game_req":
                c["enter_game"].append({"t": t, "reconnect": e.get("reconnect"),
                                        "seq": e.get("seq"), "push_seq": e.get("push_seq")})
            else:
                other[ev] += 1

    out_conns = []
    for peer, c in conns.items():
        a, b = parse_t(c["accept"]), parse_t(c["close"]) if c["close"] else None
        out_conns.append({
            "peer": peer, "accept": c["accept"], "close": c["close"],
            "durS": round((b - a), 1) if (a and b) else None,
            "tcp_data": sum(c["msgIds"].values()),
            "msgIds": dict(c["msgIds"]),
            "ack_frames": c["frames"],
            "gcm_sent": c["gcm_sent"], "gcm_fail": c["gcm_fail"],
            "enter_game": c["enter_game"],
            "reconnect": [x.get("reconnect") for x in c["enter_game"]],
            "worldmap_sent": c["worldmap_sent"], "worldmap_skip": c["worldmap_skip"],
        })

    conns_with_9100 = [x for x in out_conns if x["msgIds"].get("9100", 0) > 0]
    reconn_conns = [x for x in out_conns if any(r is True for r in x["reconnect"])]
    res = {
        "log": path,
        "bytes": os.path.getsize(path),
        "flags": flags,
        "window": {"from": time.strftime("%H:%M:%S", time.localtime(t0)) if t0 else None,
                   "to": time.strftime("%H:%M:%S", time.localtime(t1)) if t1 else None,
                   "spanS": round((t1 - t0), 1) if (t0 and t1) else None},
        "connections": len(out_conns),
        "conns_with_9100": len(conns_with_9100),
        "reconnect_conns": len(reconn_conns),
        "task_sync_events": task_sync_ev,
        "n_task_sync_sent": sum(1 for x in task_sync_ev if x["ev"] == "task_sync_sent"),
        "seq9100": "".join("T" if x["msgIds"].get("9100", 0) else "-" for x in out_conns),
        "conns": out_conns,
        "other_events": dict(other),
    }
    # 判据（顺位 3 的一步）
    if res["connections"] >= 2 and res["conns_with_9100"] >= 2:
        res["verdict"] = "RECONNECT_RESENDS_9100"
    elif res["connections"] >= 2:
        res["verdict"] = "RECONNECT_NO_9100"
    else:
        res["verdict"] = "SINGLE_CONN"

    if as_json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        print("=== %s (%d B) ===" % (os.path.basename(path), res["bytes"]))
        print("flags: %s" % json.dumps(flags, ensure_ascii=False))
        print("window: %s → %s (%.1f s)" % (res["window"]["from"], res["window"]["to"],
                                            res["window"]["spanS"] or -1))
        print("connections=%d · with_9100=%d · task_sync_sent=%d · verdict=%s"
              % (res["connections"], res["conns_with_9100"], res["n_task_sync_sent"], res["verdict"]))
        for c in out_conns:
            print("  %s accept=%s close=%s dur=%ss tcp_data=%s reconnect=%s msgIds=%s wm_sent=%d wm_skip=%d gcm_fail=%d"
                  % (c["peer"], c["accept"], c["close"], c["durS"], c["tcp_data"],
                     c["reconnect"], json.dumps(c["msgIds"]), c["worldmap_sent"],
                     c["worldmap_skip"], c["gcm_fail"]))
        for x in task_sync_ev:
            print("  TASK_SYNC %s n_sent=%s why=%s len=%s body_len=%s sha=%s %s"
                  % (x["ev"], x["n_sent"], x["why"], x["len"], x["body_len"],
                     x["body_sha256"], x["err"] or ""))
        if other:
            print("other: %s" % json.dumps(dict(other), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
