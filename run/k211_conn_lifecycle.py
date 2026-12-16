# -*- coding: utf-8 -*-
"""k211_conn_lifecycle：gate 日志的「连接生命周期」判据面（10 s 断开归因用）。

回答（每条 TCP 连接一行 + 全局分布）：
  ① 活了多久、由哪一侧关闭（eof=对端 FIN / recv_err=RST 或本地中止 / gate_timeout60）
  ② 关闭前客户端最后一次发帧是什么 msgId、距关闭多久（= 客户端静默期）
  ③ 服务端最后一次发帧距关闭多久（= 服务端停发后多久被关）
  ④ 该连接窗口内 UDP 事件几条（KCP 通道是否在跑）、首帧延迟
  ⑤ dur 与两个差值是否集中在 10.0 s（定时器类）还是离散（事件类）

用法：
  py-run workspace:azupro/raw/azupro/run/k211_conn_lifecycle.py <gate日志> [--json] [--bucket 0.5]

判据（末行 VERDICT）：
  TIMER_10S      dur 在 10.0±1.0 s 的连接 ≥80% 且 ≥3 条 → 超时/定时器类，不是业务事件
  NARROW_PEAK    dur 有窄峰（>60% 落在一个桶）但不在 10 s → 报峰值桶
  EVENT_DRIVEN   dur 离散 → 看 close-last_rx / close-last_tx 两个差值哪边集中
  SINGLE_CONN    只有 1 条连接

兼容：旧日志无 conn 字段 → 按 peer 归组、reason=unknown（dur 仍可算）。
"""
import collections
import json
import os
import re
import sys
import time

SENT_EV = ("tcp_ack_sent", "gcm_sent", "worldmap_sent", "wm_battle_sent", "wm_keep_sent",
           "scenemode_sent", "task_sync_sent", "udp_login_reply", "enter_game_rsp",
           "mask_reply_sent")
RX_EV = ("tcp_data", "gcm_open_ok")


def abs_ms(t):
    """'2026-12-07T02:58:43.760' → epoch ms；解析失败返回 None。"""
    if not t:
        return None
    try:
        if "." in t:
            head, frac = t.split(".", 1)
            base = time.mktime(time.strptime(head[:19], "%Y-%m-%dT%H:%M:%S"))
            return int(base * 1000) + int((frac + "000")[:3])
        return int(time.mktime(time.strptime(t[:19], "%Y-%m-%dT%H:%M:%S")) * 1000)
    except Exception:
        return None


def resolve(p):
    """受控根前缀 / 同目录相对名解析（py-run 的 argv 是裸字符串）。"""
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


def pct(xs, q):
    if not xs:
        return None
    s = sorted(xs)
    i = min(len(s) - 1, max(0, int(round(q * (len(s) - 1)))))
    return s[i]


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    if len(sys.argv) < 2:
        print("usage: k211_conn_lifecycle.py <gate_log.jsonl> [--json] [--bucket 0.5]")
        return 2
    path = resolve(sys.argv[1])
    as_json = "--json" in sys.argv
    bucket = 0.5
    for i, a in enumerate(sys.argv):
        if a == "--bucket" and i + 1 < len(sys.argv):
            bucket = float(sys.argv[i + 1])

    conns = collections.OrderedDict()
    udp_abs = []
    flags = {}
    bad = 0
    span = [None, None]

    def bucket_key(ms):
        return round((ms / 1000.0) / bucket) * bucket

    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                e = json.loads(line)
            except Exception:
                bad += 1
                continue
            ev = e.get("ev")
            t = e.get("t")
            ams = abs_ms(t)
            if ams:
                span[0] = ams if span[0] is None else min(span[0], ams)
                span[1] = ams if span[1] is None else max(span[1], ams)
            if ev == "listen":
                flags = {k: e.get(k) for k in ("tcp", "udp", "account", "task_sync",
                                                "worldmap", "wm_five") if k in e}
                continue
            if ev in ("udp", "ack_sent", "udp_login_reply", "udp_unknown", "udp_recv_err"):
                if ams:
                    udp_abs.append((ams, ev))
                continue
            peer = e.get("peer")
            if not peer:
                continue
            key = e.get("conn")
            if key is None:
                key = peer  # 旧日志：按 peer 归组
            c = conns.get(key)
            if c is None:
                c = conns[key] = {
                    "key": key, "peer": peer, "accept_ms": None, "close_ms": None,
                    "reason": None, "errno": None, "rx_frames": None,
                    "first_rx_el": None, "last_rx_el": None, "last_rx_len": None,
                    "last_tx_el": None, "last_tx_ev": None, "tx_count": 0,
                    "msgIds": collections.Counter(), "udp_n": 0, "udp_first_el": None,
                    "udp_last_el": None, "rx_seq": [],
                }
            el = e.get("el_ms")
            if el is None and ams and c["accept_ms"]:
                el = ams - c["accept_ms"]
            if ev == "tcp_accept":
                c["accept_ms"] = ams
            elif ev in ("tcp_eof", "tcp_recv_err", "tcp_closed"):
                if ev == "tcp_closed":
                    c["close_ms"] = (c["accept_ms"] + e["dur_ms"]) if (c["accept_ms"] and e.get("dur_ms") is not None) else ams
                    c["reason"] = e.get("reason") or c["reason"]
                    c["errno"] = e.get("errno") if e.get("errno") is not None else c["errno"]
                    if e.get("rx_frames") is not None:
                        c["rx_frames"] = e["rx_frames"]
                    lr = e.get("last_rx") or {}
                    if lr.get("el_ms") is not None:
                        c["last_rx_el"] = lr["el_ms"]
                        c["last_rx_len"] = lr.get("len")
                else:
                    if c["reason"] is None:
                        c["reason"] = "eof" if ev == "tcp_eof" else "recv_err"
                    if ev == "tcp_recv_err":
                        c["errno"] = e.get("errno")
                    if c["close_ms"] is None:
                        c["close_ms"] = ams
                    if e.get("rx_frames") is not None:
                        c["rx_frames"] = e["rx_frames"]
                    lr = e.get("last_rx") or {}
                    if lr.get("el_ms") is not None:
                        c["last_rx_el"] = lr["el_ms"]
                        c["last_rx_len"] = lr.get("len")
            elif ev in RX_EV:
                mid = e.get("msgId")
                if mid is not None:
                    c["msgIds"][str(mid)] += 1
                if el is not None:
                    if c["first_rx_el"] is None:
                        c["first_rx_el"] = el
                    c["last_rx_el"] = el
                    c["rx_seq"].append([el, mid, e.get("body_len")])
            elif ev in SENT_EV:
                c["tx_count"] += 1
                if el is not None:
                    c["last_tx_el"] = el
                    c["last_tx_ev"] = "%s%s" % (ev, (":%s" % e["msgId"]) if e.get("msgId") else "")

    rows = []
    for c in conns.values():
        acc, cls = c["accept_ms"], c["close_ms"]
        if acc is None and cls is None:
            continue
        dur = (cls - acc) if (acc is not None and cls is not None) else None
        # UDP 落在该连接窗口内的条数（UDP 无 conn 归属，用绝对时间窗）
        udp_win = []
        if acc is not None and dur is not None:
            udp_win = [x for x in udp_abs if acc <= x[0] <= cls]
        rows.append({
            "conn": c["key"], "peer": c["peer"],
            "accept_t": time.strftime("%H:%M:%S", time.localtime(acc / 1000.0)) if acc else None,
            "dur_ms": dur, "dur_s": round(dur / 1000.0, 2) if dur is not None else None,
            "reason": c["reason"] or "unknown", "errno": c["errno"],
            "rx_frames": c["rx_frames"], "msgIds": dict(c["msgIds"]),
            "first_rx_el": c["first_rx_el"], "last_rx_el": c["last_rx_el"],
            "close_minus_last_rx": (dur - c["last_rx_el"]) if (dur is not None and c["last_rx_el"] is not None) else None,
            "last_tx_el": c["last_tx_el"], "last_tx_ev": c["last_tx_ev"],
            "close_minus_last_tx": (dur - c["last_tx_el"]) if (dur is not None and c["last_tx_el"] is not None) else None,
            "tx_count": c["tx_count"],
            "udp_n": len(udp_win),
            "udp_ev": [x[1] for x in udp_win],
            "last_rx_mid": c["rx_seq"][-1][1] if c["rx_seq"] else None,
            "last_rx_mid_last3": [x[1] for x in c["rx_seq"][-3:]],
            "rx_tail": c["rx_seq"][-6:],
        })
    rows.sort(key=lambda r: (r["dur_ms"] is None, r["dur_ms"] or 0))

    durs = [r["dur_s"] for r in rows if r["dur_s"] is not None]
    cml_rx = [r["close_minus_last_rx"] for r in rows if r["close_minus_last_rx"] is not None]
    cml_tx = [r["close_minus_last_tx"] for r in rows if r["close_minus_last_tx"] is not None]
    reasons = collections.Counter(r["reason"] for r in rows)
    lastrx_hist = collections.Counter(str(r["last_rx_mid"]) for r in rows)

    def hist(xs):
        """秒桶（dur_s）。"""
        h = collections.Counter()
        for x in xs:
            h[round(x / bucket) * bucket] += 1
        return {"%+.1fs" % k: v for k, v in sorted(h.items())}

    def hist_ms(xs):
        """毫秒桶（100 ms），标签 ms。"""
        h = collections.Counter()
        for x in xs:
            h[int(round(x / 100.0)) * 100] += 1
        return {"%dms" % k: v for k, v in sorted(h.items())}

    near10 = [d for d in durs if abs(d - 10.0) <= 1.0]
    res = {
        "log": path, "bytes": os.path.getsize(path), "bad_json": bad, "flags": flags,
        "window": {"span_s": round((span[1] - span[0]) / 1000.0, 1) if (span[0] and span[1]) else None},
        "connections": len(rows),
        "reasons": dict(reasons),
        "dur_s": {"min": min(durs) if durs else None, "p50": pct(durs, .5), "mean": round(sum(durs) / len(durs), 2) if durs else None,
                  "p90": pct(durs, .9), "max": max(durs) if durs else None, "hist": hist(durs)},
        "close_minus_last_rx_ms": {"p50": pct(cml_rx, .5), "min": min(cml_rx) if cml_rx else None,
                                   "max": max(cml_rx) if cml_rx else None, "hist": hist_ms(cml_rx)},
        "close_minus_last_tx_ms": {"p50": pct(cml_tx, .5), "min": min(cml_tx) if cml_tx else None,
                                   "max": max(cml_tx) if cml_tx else None, "hist": hist_ms(cml_tx)},
        "conns_near_10s": len(near10),
        "conns_near_10s_ratio": round(len(near10) / len(durs), 3) if durs else None,
        "conns_with_udp": sum(1 for r in rows if r["udp_n"] > 0),
        "rows": rows,
    }
    if len(rows) <= 1:
        verdict = "SINGLE_CONN"
    elif durs and len(near10) / len(durs) >= 0.8:
        verdict = "TIMER_10S"
    else:
        h = collections.Counter(round(d / bucket) * bucket for d in durs)
        top, n = (h.most_common(1)[0] if h else (0, 0))
        if durs and n / len(durs) > 0.6:
            verdict = "NARROW_PEAK@%+.1fs" % top
        else:
            verdict = "EVENT_DRIVEN"
    res["verdict"] = verdict

    if as_json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
        return 0

    print("=== %s (%d B, span %.1f s) ===" % (os.path.basename(path), res["bytes"],
                                              res["window"]["span_s"] or -1))
    print("flags: %s" % json.dumps(flags, ensure_ascii=False))
    print("connections=%d reasons=%s" % (len(rows), json.dumps(dict(reasons), ensure_ascii=False)))
    print("dur_s: min=%s p50=%s mean=%s p90=%s max=%s  near10s=%d/%d (%s)"
          % (res["dur_s"]["min"], res["dur_s"]["p50"], res["dur_s"]["mean"],
             res["dur_s"]["p90"], res["dur_s"]["max"],
             res["conns_near_10s"], len(durs), res["conns_near_10s_ratio"]))
    print("dur hist: %s" % json.dumps(res["dur_s"]["hist"], ensure_ascii=False))
    print("close-last_rx(ms): p50=%s min=%s max=%s hist=%s"
          % (res["close_minus_last_rx_ms"]["p50"], res["close_minus_last_rx_ms"]["min"],
             res["close_minus_last_rx_ms"]["max"],
             json.dumps(res["close_minus_last_rx_ms"]["hist"], ensure_ascii=False)))
    print("close-last_tx(ms): p50=%s min=%s max=%s hist=%s"
          % (res["close_minus_last_tx_ms"]["p50"], res["close_minus_last_tx_ms"]["min"],
             res["close_minus_last_tx_ms"]["max"],
             json.dumps(res["close_minus_last_tx_ms"]["hist"], ensure_ascii=False)))
    print("conns_with_udp=%d / %d · last_rx_msgId=%s"
          % (res["conns_with_udp"], len(rows), json.dumps(dict(lastrx_hist), ensure_ascii=False)))
    print("  conn | accept | peer | dur_s | reason(errno) | rx | first_rx | last_rx | close-last_rx | lastRx | last_tx(ev) | close-last_tx | udp")
    for r in rows:
        print("  %s | %s | %s | %s | %s(%s) | %s | %s | %s | %s | %s%s | %s(%s) | %s | %s %s"
              % (r["conn"], r["accept_t"], r["peer"], r["dur_s"], r["reason"], r["errno"],
                 r["rx_frames"], r["first_rx_el"], r["last_rx_el"], r["close_minus_last_rx"],
                 r["last_rx_mid"], r["last_rx_mid_last3"], r["last_tx_el"], r["last_tx_ev"],
                 r["close_minus_last_tx"], r["udp_n"], ",".join(r["udp_ev"][:4])))
    print("VERDICT=%s" % verdict)
    return 0


if __name__ == "__main__":
    sys.exit(main())
