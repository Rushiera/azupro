# -*- coding: utf-8 -*-
"""k222 —— 「客户端发了什么、我们回了什么」全量对照（未接线清单的来源）。

判据三态（每个 msgId）：
  FULL   = 至少一次 gcm_sent/tcp_ack_sent 同 msgId 且 body_len > 0（有语义应答）
  EMPTY  = 只有 mask_reply_sent / 空体同 msgId 应答（能清遮罩，但功能没接）
  NONE   = 从未回过（功能必然不可用）

用法：py-run workspace:azupro/raw/azupro/run/k222_unwired_inventory.py <gate_*.jsonl> [more...] [--json out.json]
输出：按 rx 次数降序的三态表 + 未接线清单（EMPTY / NONE）。
"""
import collections
import json
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

paths = []
out_json = None
argv = sys.argv[1:]
i = 0
while i < len(argv):
    if argv[i] == "--json" and i + 1 < len(argv):
        out_json = argv[i + 1]
        i += 2
        continue
    paths.append(argv[i])
    i += 1
if not paths:
    print("usage: k222_unwired_inventory.py <gate_*.jsonl> [more...] [--json out.json]")
    raise SystemExit(2)

rx_n = collections.Counter()
rx_name = {}
tx_full = collections.Counter()
tx_empty = collections.Counter()
tx_full_len = collections.defaultdict(int)
rx_conns = collections.defaultdict(set)
ev_c = collections.Counter()
remark = collections.Counter()

for path in paths:
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            ev = o.get("ev")
            ev_c[ev] += 1
            mid = o.get("msgId")
            if not isinstance(mid, int):
                continue
            if ev in ("gcm_open_ok", "tcp_data"):
                rx_n[mid] += 1
                if o.get("name"):
                    rx_name[mid] = o["name"]
                if o.get("conn") is not None:
                    rx_conns[mid].add(o["conn"])
                continue
            if ev == "tcp_ack_sent":
                for s in o.get("sent") or []:
                    m = s.get("msgId")
                    if not isinstance(m, int):
                        continue
                    if (s.get("body_len") or 0) > 0:
                        tx_full[m] += 1
                        tx_full_len[m] = max(tx_full_len[m], s.get("body_len") or 0)
                    else:
                        tx_empty[m] += 1
                continue
            if ev == "mask_reply_sent":
                tx_empty[mid] += 1
                remark[mid] += 1
                continue
            if ev == "gcm_sent":
                # gcm 帧总长 = 25 头 + 16 tag + body；空体帧实测 49 B
                bl = max(0, (o.get("len") or 0) - 49)
                if bl > 0:
                    tx_full[mid] += 1
                    tx_full_len[mid] = max(tx_full_len[mid], bl)
                else:
                    tx_empty[mid] += 1
                continue
            if isinstance(ev, str) and ev.endswith("_sent"):
                bl = o.get("body_len")
                if isinstance(bl, int) and bl > 0:
                    tx_full[mid] += 1
                    tx_full_len[mid] = max(tx_full_len[mid], bl)
                else:
                    tx_empty[mid] += 1

rows = []
for mid, n in rx_n.items():
    if tx_full[mid]:
        st = "FULL"
    elif tx_empty[mid]:
        st = "EMPTY"
    else:
        st = "NONE"
    rows.append((n, mid, tx_name := (rx_name.get(mid) or "?"), st,
                 tx_full.get(mid, 0), tx_empty.get(mid, 0), tx_full_len.get(mid, 0),
                 len(rx_conns.get(mid, ()))))
rows.sort(key=lambda r: (-r[0], r[1]))

print("FILES=%d  events=%s" % (len(paths), dict(ev_c.most_common(12))))
print("RX_distinct=%d  FULL=%d  EMPTY=%d  NONE=%d"
      % (len(rows), sum(1 for r in rows if r[3] == "FULL"),
         sum(1 for r in rows if r[3] == "EMPTY"),
         sum(1 for r in rows if r[3] == "NONE")))
print()
print("| rx | msgId | name | 态 | full | empty | maxBody | conns |")
print("|--:|--:|:--|:--:|--:|--:|--:|--:|")
for n, mid, name, st, nf, ne, bl, nc in rows:
    print("| %d | %d | %s | %s | %d | %d | %d | %d |" % (n, mid, name, st, nf, ne, bl, nc))

print()
print("=== 未接线清单（EMPTY=只清遮罩 / NONE=从未回）按 rx 降序 ===")
for n, mid, name, st, nf, ne, bl, nc in rows:
    if st == "FULL":
        continue
    print("%-5s %6d  %-38s rx=%-4d conns=%d  empty_reply=%d"
          % (st, mid, name, n, nc, ne))

if out_json:
    payload = [{"rx": n, "msgId": mid, "name": name, "state": st,
                "full": nf, "empty": ne, "max_body": bl, "conns": nc}
               for n, mid, name, st, nf, ne, bl, nc in rows]
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)
    print("\nout=" + out_json)
