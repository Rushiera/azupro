# -*- coding: utf-8 -*-
"""从 gate 台账统计「客户端发来但无对应响应」的 msgId —— 遮罩超时（NetMsgMaskPlugin）候选。

用法：python k217_mask_candidates.py <gate_*.jsonl> [more...]
判据：某 msgId 在 rx（gcm_open_ok / tcp_data）出现，但从未出现在任一 *_sent 里
      ⇒ 客户端 m_MsgMaskCache 里该 (msgId,seq) 永不清除 ⇒ MaskTimeLimit(10 s) 到点 → Disconnect(true)
输出：摘要 + NO_REPLY 清单 + rx/tx 全量对照（按 rx 次数降序，前 60 行）。
"""
import collections
import json
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

if len(sys.argv) < 2:
    print("usage: k217_mask_candidates.py <gate_*.jsonl> [more...]")
    raise SystemExit(2)

rx = collections.Counter()
tx = collections.Counter()
rx_name = {}
rx_conns = collections.defaultdict(set)
fail = collections.Counter()
total = 0

for path in sys.argv[1:]:
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            total += 1
            ev = o.get("ev")
            if ev in ("gcm_open_ok", "tcp_data"):
                mid = o.get("msgId")
                if isinstance(mid, int):
                    rx[mid] += 1
                    if o.get("name"):
                        rx_name[mid] = o.get("name")
                    if o.get("conn") is not None:
                        rx_conns[mid].add(o.get("conn"))
            elif ev == "gcm_open_fail":
                fail[o.get("err", "?")] += 1
            elif ev == "tcp_ack_sent":
                for s in o.get("sent") or []:
                    mid = s.get("msgId")
                    if isinstance(mid, int):
                        tx[mid] += 1
            elif isinstance(ev, str) and ev.endswith("_sent"):
                mid = o.get("msgId")
                if isinstance(mid, int):
                    tx[mid] += 1

print("EVENTS=%d  RX_distinct=%d  TX_distinct=%d  gcm_open_fail=%d (%s)"
      % (total, len(rx), len(tx), sum(fail.values()), dict(fail)))

noreply = [m for m in rx if tx.get(m, 0) == 0]
print("NO_REPLY_COUNT=%d" % len(noreply))
for mid in sorted(noreply, key=lambda m: -rx[m]):
    print("NO_REPLY  %5d  rx=%-4d conns=%d  name=%s"
          % (mid, rx[mid], len(rx_conns[mid]), rx_name.get(mid)))

print("--- 全量对照（按 rx 降序，前 60） ---")
for mid in sorted(rx, key=lambda m: -rx[m])[:60]:
    print("%5d  rx=%-4d tx=%-4d conns=%-3d %s"
          % (mid, rx[mid], tx.get(mid, 0), len(rx_conns[mid]), rx_name.get(mid)))
