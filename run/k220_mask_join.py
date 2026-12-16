# -*- coding: utf-8 -*-
"""k220_mask_join.py — 遮罩面「gate 台账 × 客户端采样」联合判据（todo #147）。

一条命令回答三件事（每条连接一行 + 全局 VERDICT）：
  ① 这条连接上客户端发过哪些「没人回的」候选 msgId（含 seq）——gate 侧 rx 有、tx 无
  ② 我们补答了没有（`mask_reply_sent` / `gcm_sent` 的 msgId+seq 是否与请求对上）
  ③ 客户端 `m_MsgMaskCache` 在那条连接里长什么样（k219 采样：>0 的样本数 / 最大值 / 是否归 0）

判据（为什么这样判）：
  key = (msgId << 32) | seqNo（NetMsgMaskPlugin.GetMessageKey 汇编）
  ⇒ 只有 msgId **与** seq 都对上，`HideNetMask` 才能把 key 从 cache 里摘掉；
    只对上 msgId（seq 不同）在我们日志里看起来「回了」，客户端却清不掉。
  因此 ② 的判据必须带 seq，不能用「msgId 出现过」代替。

用法：
  py-run workspace:azupro/raw/azupro/run/k220_mask_join.py <gate.jsonl> <k219.jsonl> [--json]
  py-run workspace:azupro/raw/azupro/run/k220_mask_join.py gate_ms1.jsonl k219_ms1.jsonl --cand 9100,10784,10807,11073,5900,9596
回归基线（离线，不碰游戏）：
  py-run workspace:azupro/raw/azupro/run/k220_mask_join.py gate_ts5.jsonl k220_selftest_k219.jsonl
  → `RING_PERSISTS_UNREPLIED`（36 连接有候选 / 0 回）；`k220_selftest_k219.jsonl` 是占位采样（只验 gate 侧列与时间窗对齐）

VERDICT：
  RING_GONE                dur p50 > 60 s（遮罩环消失）且候选都被回
  RING_PERSISTS_UNREPLIED  dur 集中在 ~10 s 且多数候选没被回 → 回到「补应答」
  REPLY_INEFFECTIVE        dur 集中在 ~10 s 但候选都回了 → seq/key 不匹配或应答形状不认（§五-2）
  NO_CANDIDATE_OBSERVED    没有候选 msgId 出现 → 本窗口不覆盖遮罩触发点（换窗口/换阶段）
  CLIENT_UNRESOLVED        k219 全程 UNRESOLVED/UNRELIABLE → 客户端面无判据（只给 gate 侧）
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
DEFAULT_CAND = [9100, 10784, 10807, 11073, 5900, 9596]
# 本闸按设计不回同 msgId 的候选（开 `--worldmap` 时由 9103 WorldMapSync 替代）——不计入「漏答」
EXPECTED_NO_SAME_ID = {9100}


def abs_ms(t):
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


def pct(xs, q):
    if not xs:
        return None
    s = sorted(xs)
    return s[min(len(s) - 1, max(0, int(round(q * (len(s) - 1)))))]


def resolve(p):
    """受控根前缀 / 同目录相对名解析（py-run 的 argv 是裸字符串，不吃 `workspace:` 寻址）。"""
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


def tail_seq(tail_hex):
    """帧头 18 B 的 tail：error(2) seq(4) pushSeq(4) sig(8) → seq = BE u32 @2..6。"""
    if not tail_hex or len(tail_hex) < 12:
        return None
    try:
        b = bytes.fromhex(tail_hex)
    except Exception:
        return None
    if len(b) < 6:
        return None
    return int.from_bytes(b[2:6], "big")


def load_gate(path):
    conns = collections.OrderedDict()
    span = [None, None]
    flags = {}
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                e = json.loads(line)
            except Exception:
                continue
            ev = e.get("ev")
            ams = abs_ms(e.get("t"))
            if ams:
                span[0] = ams if span[0] is None else min(span[0], ams)
                span[1] = ams if span[1] is None else max(span[1], ams)
            if ev == "listen":
                flags = {k: e.get(k) for k in ("mask_reply", "conn_ttl", "gcm_echo",
                                               "worldmap", "task_sync") if k in e}
                continue
            peer = e.get("peer")
            key = e.get("conn")
            if key is None:
                key = peer
            if key is None:
                continue
            c = conns.get(key)
            if c is None:
                c = conns[key] = {"conn": key, "peer": peer, "accept_ms": None, "close_ms": None,
                                  "dur_ms": None, "reason": None, "rx": [], "tx": [], "flags": {}}
            el = e.get("el_ms")
            if ev == "tcp_accept":
                c["accept_ms"] = ams
            elif ev == "tcp_closed":
                c["dur_ms"] = e.get("dur_ms")
                if e.get("reason") is not None:
                    c["reason"] = e.get("reason")
                if c["accept_ms"] and e.get("dur_ms") is not None:
                    c["close_ms"] = c["accept_ms"] + e["dur_ms"]
                else:
                    c["close_ms"] = ams
            elif ev in ("tcp_eof", "tcp_recv_err"):
                c["reason"] = c["reason"] or ("eof" if ev == "tcp_eof" else "recv_err")
                c["close_ms"] = c["close_ms"] or ams
            elif ev in RX_EV:
                mid = e.get("msgId")
                if mid is not None:
                    c["rx"].append({"el": el, "ms": ams, "msgId": mid,
                                    "seq": tail_seq(e.get("tail")), "len": e.get("body_len")})
            elif ev in SENT_EV:
                if ev == "tcp_ack_sent":
                    for s in e.get("sent") or []:
                        c["tx"].append({"el": el, "ms": ams, "msgId": s.get("msgId"),
                                        "seq": tail_seq(s.get("tail")), "ev": ev})
                else:
                    c["tx"].append({"el": el, "ms": ams, "msgId": e.get("msgId"),
                                    "seq": tail_seq(e.get("tail")), "ev": ev})
    return conns, span, flags


def load_client(path):
    samples = []
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            o["ms"] = abs_ms(o.get("t"))
            samples.append(o)
    return samples


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    as_json = "--json" in sys.argv
    cand = list(DEFAULT_CAND)
    for i, a in enumerate(sys.argv):
        if a == "--cand" and i + 1 < len(sys.argv):
            cand = [int(x) for x in sys.argv[i + 1].split(",") if x.strip()]
    if len(args) < 2:
        print("usage: k220_mask_join.py <gate.jsonl> <k219.jsonl> [--cand id,id] [--json]")
        return 2

    conns, span, flags = load_gate(resolve(args[0]))
    samples = load_client(resolve(args[1]))
    cand_set = set(cand)

    rows = []
    for c in conns.values():
        acc = c["accept_ms"]
        dur = c["dur_ms"]
        if acc is None and c["close_ms"] is None:
            continue
        # 未关闭的连接（仍在活）：终点取日志尾，dur 只是**下界**。
        # 不这么做时这类连接既算不出 dur，也拿不到任何客户端采样——曾把一次
        # 110 s / 214 条采样的窗口整条丢成 samp=0（误读成「客户端无读数」）。
        is_open = c["close_ms"] is None
        end_ms = c["close_ms"] if c["close_ms"] else span[1]
        if dur is None and acc and end_ms:
            dur = end_ms - acc
        # 候选 rx（只看候选集；其余 msgId 只计数）
        pairs = []
        for r in c["rx"]:
            if r["msgId"] in cand_set:
                pairs.append((r["msgId"], r["seq"], r["el"], r["ms"]))
        uniq = collections.OrderedDict()
        for mid, seq, el, ms in pairs:
            uniq[(mid, seq)] = {"msgId": mid, "seq": seq, "el_ms": el, "ms": ms}
        tx_pairs = set()
        for t in c["tx"]:
            if t["msgId"] in cand_set:
                tx_pairs.add((t["msgId"], t["seq"]))
        needed = list(uniq.values())
        replied = [p for p in needed if (p["msgId"], p["seq"]) in tx_pairs]
        replied_mid_only = [p for p in needed
                            if (p["msgId"], p["seq"]) not in tx_pairs
                            and any(t["msgId"] == p["msgId"] for t in c["tx"])]
        unreplied = [p for p in needed if (p["msgId"], p["seq"]) not in tx_pairs]
        # 「本闸按设计不回」的候选：9100 在 `--worldmap` 下由 9103 推送替代（B-接入面 §19.8），
        # 它落在 unreplied 里是**预期**，不能当漏答计数（否则判决永远出 RING_PERSISTS）。
        expected = [p for p in unreplied
                    if p["msgId"] in EXPECTED_NO_SAME_ID and flags.get("worldmap")]
        unreplied = [p for p in unreplied if not any(p is q for q in expected)]

        # 客户端采样（落在该连接窗口内）
        win = [s for s in samples
               if s["ms"] is not None and acc and end_ms
               and acc - 500 <= s["ms"] <= end_ms + 500]
        ns = [s.get("n") for s in win if isinstance(s.get("n"), int)]
        bad = [s for s in win if (s.get("selfcheck") or {}).get("ok") is False]
        cache_first_nz = next((s for s in win if isinstance(s.get("n"), int) and s["n"] > 0), None)
        cache_last = win[-1] if win else None
        cache_zero_after_nz = None
        if cache_first_nz:
            for s in win:
                if s["ms"] and cache_first_nz["ms"] and s["ms"] > cache_first_nz["ms"] \
                        and isinstance(s.get("n"), int) and s["n"] == 0:
                    cache_zero_after_nz = round((s["ms"] - cache_first_nz["ms"]) / 1000.0, 2)
                    break
        rows.append({
            "conn": c["conn"], "peer": c["peer"],
            "accept": time.strftime("%H:%M:%S", time.localtime(acc / 1000.0)) if acc else None,
            "accept_ms": acc,
            "dur_s": round(dur / 1000.0, 2) if dur is not None else None,
            "open": is_open,
            "reason": c["reason"],
            "rx_n": len(c["rx"]), "tx_n": len(c["tx"]),
            "cand_rx": [{"msgId": p["msgId"], "seq": p["seq"]} for p in needed],
            "cand_replied": [{"msgId": p["msgId"], "seq": p["seq"]} for p in replied],
            "cand_seq_mismatch": [{"msgId": p["msgId"], "seq": p["seq"]} for p in replied_mid_only],
            "cand_unreplied": [{"msgId": p["msgId"], "seq": p["seq"]} for p in unreplied],
            "cand_expected": [{"msgId": p["msgId"], "seq": p["seq"]} for p in expected],
            "client_samples": len(win),
            "client_bad": len(bad),
            "cache_max": max(ns) if ns else None,
            "cache_nonzero": sum(1 for n in ns if n > 0),
            "cache_zero_after_nz_s": cache_zero_after_nz,
            "cache_last": (cache_last.get("n") if cache_last else None),
            "timer_last": (cache_last.get("timer") if cache_last else None),
            "status_hist": collections.Counter(s.get("status_name") for s in win if s.get("status_name")),
        })

    # 「孤立起点」= 与上一条连接相隔 ≥30 s 的 accept（典型形态：每次启动后的首连 ≈23 s）。
    # 它们把 p50 拉低，使 RING_GONE 的 p50>60 阈值结构性不可达 ⇒ 单列，不算进稳态 p50。
    prev_acc = None
    for r in sorted(rows, key=lambda x: x.get("accept_ms") or 0):
        a = r.get("accept_ms")
        r["isolated_start"] = bool(a and (prev_acc is None or a - prev_acc >= 30000))
        if a:
            prev_acc = a

    durs = [r["dur_s"] for r in rows if r["dur_s"] is not None]
    steady_durs = [r["dur_s"] for r in rows if r["dur_s"] is not None and not r.get("isolated_start")]
    p50 = pct(durs, .5)
    p50_steady = pct(steady_durs, .5)
    near10 = (sum(1 for d in durs if abs(d - 10.0) <= 1.0) / len(durs)) if durs else None
    max_dur = max(durs) if durs else None
    n_isolated = sum(1 for r in rows if r.get("isolated_start"))
    n_cand_rows = [r for r in rows if r["cand_rx"]]
    fully_replied = [r for r in n_cand_rows if r["cand_rx"] and not r["cand_unreplied"]]
    not_replied = [r for r in n_cand_rows if r["cand_unreplied"]]
    unresolved = [r for r in rows if r["client_samples"] == 0
                  or (r["client_bad"] and r["client_bad"] >= max(1, r["client_samples"] // 2))]
    all_samples = sum(r["client_samples"] for r in rows)

    if not durs:
        verdict = "NO_CONNECTION"
    elif near10 is not None and near10 >= 0.8:
        # 环还在：按「补答有没有」分成两种病因
        if not n_cand_rows:
            verdict = "NO_CANDIDATE_OBSERVED"
        elif len(not_replied) * 2 > len(n_cand_rows):
            verdict = "RING_PERSISTS_UNREPLIED"
        else:
            verdict = "REPLY_INEFFECTIVE"
    elif near10 is not None and near10 <= 0.2 and max_dur and max_dur >= 60.0:
        # 环消失：判据用「≈10 s 占比」+「至少一条活过 60 s」，不用 p50（含首连时结构性不可达）
        verdict = "RING_GONE"
    elif all_samples == 0 and len(rows) > 0:
        verdict = "CLIENT_UNRESOLVED"
    else:
        verdict = "MIXED"

    res = {
        "gate": args[0], "client": args[1], "cand": cand, "gate_flags": flags,
        "window_s": round((span[1] - span[0]) / 1000.0, 1) if (span[0] and span[1]) else None,
        "connections": len(rows),
        "dur_s": {"p50": p50, "min": min(durs) if durs else None, "max": max(durs) if durs else None},
        "near10_ratio": round(near10, 3) if near10 is not None else None,
        "dur_s_steady": {"p50": p50_steady, "n": len(steady_durs)},
        "conns_isolated_start": n_isolated,
        "conns_expected_unreplied": len([r for r in rows if r.get("cand_expected")]),
        "reasons": dict(collections.Counter(r["reason"] for r in rows)),
        "conns_with_cand": len(n_cand_rows),
        "conns_fully_replied": len(fully_replied),
        "conns_unreplied": len(not_replied),
        "conns_client_unresolved": len(unresolved),
        "client_samples_total": all_samples,
        "cache_max_overall": max([r["cache_max"] or 0 for r in rows] or [0]),
        "verdict": verdict,
        "rows": rows,
    }
    if as_json:
        print(json.dumps(res, ensure_ascii=False, indent=1, default=str))
        return 0

    print("=== k220 遮罩联合判据 ===")
    print("gate 开关 = %s" % json.dumps(flags, ensure_ascii=False))
    print("窗口 %.1fs · 连接 %d · dur p50=%s（稳态 %s / n=%d）max=%s"
          % (res["window_s"] or 0, len(rows), p50, p50_steady, len(steady_durs), res["dur_s"]["max"]))
    print("near10=%s（判决用）· 孤立起点 %d 条（＝启动首连，单列）"
          % (res["near10_ratio"], n_isolated))
    print("reasons=%s" % json.dumps(res["reasons"], ensure_ascii=False))
    print("候选 msgId 出现 %d 连接 · 全回 %d · 有未回 %d · 按设计不回 %d · 客户端无读数 %d"
          % (len(n_cand_rows), len(fully_replied), len(not_replied),
             res["conns_expected_unreplied"], len(unresolved)))
    print("客户端采样 %d 条 · cache_max=%s" % (all_samples, res["cache_max_overall"]))
    print("--- (* = 连接仍活 dur 为下界 · ~ = 孤立起点/启动首连)")
    for r in rows:
        print("%s dur=%-6s%s %-10s rx=%-3d tx=%-3d cand=%s replied=%s miss=%s exp=%s | samp=%-3d bad=%-2d cache_max=%s nz=%-3d zero_at=%s last=%s timer=%s"
              % (r["accept"], ("%s%s" % (r["dur_s"], "*" if r.get("open") else "")),
                 "~" if r.get("isolated_start") else " ",
                 r["reason"], r["rx_n"], r["tx_n"],
                 [(p["msgId"], p["seq"]) for p in r["cand_rx"]][:6],
                 [(p["msgId"], p["seq"]) for p in r["cand_replied"]][:6],
                 [(p["msgId"], p["seq"]) for p in r["cand_unreplied"]][:6],
                 [(p["msgId"], p["seq"]) for p in r["cand_expected"]][:2],
                 r["client_samples"], r["client_bad"], r["cache_max"], r["cache_nonzero"],
                 r["cache_zero_after_nz_s"], r["cache_last"], r["timer_last"]))
    print("VERDICT=%s" % verdict)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
