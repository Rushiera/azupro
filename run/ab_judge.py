"""A/B 对照判据：gate 日志的 ab_data 轮次 × 客户端日志的 SkillService / NullReferenceException 行。

用法：
  py-run workspace:azupro/raw/azupro/run/ab_judge.py <gate.jsonl> <client.log> [<client2.log> ...]

判据（§10.3-1）：
  第 1 次 5001（ab=1，data=0A 02 1A 00）后窗口内 SkillService NRE 数应为 0；
  第 2 次起（ab=2，data=0A 00 空体）后窗口内应出现 NRE。
  两次都不出 ⇒ data 被整段跳过（tag=3 假设要重审）。
口径：
  - 窗口 = [本条 ab_data 时刻, 下一条 ab_data 时刻)；末条窗口上界 = 最后一条日志时间 + 300 s。
  - 客户端日志行首时间戳形如 `[HH:MM:SS.mmm]`，只取日期内的时分秒，跨零点按「日志文件 mtime 的日期」对齐 gate 的 `t`。
"""
import json
import os
import re
import sys
import time

RE_TS = re.compile(r"^\[(\d{2}):(\d{2}):(\d{2})\.(\d{3})\]")
HITS = ("SkillService", "NullReferenceException", "DealGameEnter", "InitGame",
        "RoleInfoUpload", "EnterGameCallback", "OnReceiveMsg")
RE_UID = re.compile(r"roleUid=\[(\d+)\]")


def parse_gate(path):
    rows = []
    with open(path, encoding="utf-8", errors="replace") as f:
        for ln in f:
            try:
                r = json.loads(ln)
            except Exception:
                continue
            if r.get("ev") in ("ab_data", "tcp_data", "tcp_ack_sent", "key_derived"):
                rows.append(r)
    return rows


def tick(rec):
    """gate 记录的 't' → 秒（当日）"""
    t = rec.get("t", "")
    m = re.search(r"T(\d{2}):(\d{2}):(\d{2})\.(\d{3})", t)
    if not m:
        return None
    h, mi, s, ms = (int(x) for x in m.groups())
    return h * 3600 + mi * 60 + s + ms / 1000.0


def parse_client(path):
    """含关键字的行 → 记录；栈帧行（无时间戳）归到上一条带时间戳的行（last_sec），
    否则 `LoginManager:DealGameEnter(Int32, Object)` 这类栈帧会被漏掉。"""
    out = []
    base = None
    try:
        st = os.stat(path)
        base = time.localtime(st.st_mtime)
    except Exception:
        pass
    last_sec = None
    with open(path, encoding="utf-8", errors="replace") as f:
        for i, ln in enumerate(f, 1):
            m = RE_TS.match(ln)
            if m:
                last_sec = (int(m.group(1)) * 3600 + int(m.group(2)) * 60
                            + int(m.group(3)) + int(m.group(4)) / 1000.0)
                sec = last_sec
            else:
                sec = last_sec
            if sec is None:
                continue
            for k in HITS:
                if k in ln:
                    out.append({"line": i, "sec": sec, "kw": k, "text": ln.rstrip()[:200],
                                "file": os.path.basename(path)})
                    break
    return out, base


def main(argv):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    if len(argv) < 3:
        print(__doc__)
        return 1
    gate_path = argv[1]
    client_paths = argv[2:]
    g = parse_gate(gate_path)
    abs_ = [r for r in g if r.get("ev") == "ab_data"]
    print("== gate %s ==" % os.path.basename(gate_path))
    print("ab_data 条数 = %d" % len(abs_))
    for r in abs_:
        print("  n=%s ab=%s data_head=%s t=%s peer=%s" % (r.get("n"), r.get("ab"),
                                                          r.get("data_head"), r.get("t"), r.get("peer")))
    for r in g:
        if r.get("ev") == "key_derived":
            print("  key_derived t=%s cv=%s" % (r.get("t"), r.get("crypto_version")))
        if r.get("ev") == "tcp_ack_sent":
            print("  tcp_ack_sent t=%s frames=%s ab=%s" % (r.get("t"), r.get("frames"), r.get("ab")))
        if r.get("ev") == "tcp_data" and r.get("msgId") == 5001:
            print("  tcp_data 5001 t=%s body_len=%s" % (r.get("t"), r.get("body_len")))
    if not abs_:
        print("!! 无 ab_data 事件——gate 未带 --ab-data（仍列出客户端关键行，供对照）")

    marks = [(r.get("ab"), tick(r), r.get("data_head")) for r in abs_]
    for cp in client_paths:
        hits, base = parse_client(cp)
        print("\n== client %s ==" % os.path.basename(cp))
        print("关键行 %d 条（%s）" % (len(hits), "，".join(sorted({h["kw"] for h in hits})) or "无"))
        for h in hits:
            print("  %s:%d [%02d:%02d:%06.3f] %s | %s" % (
                h["file"], h["line"], int(h["sec"] // 3600), int(h["sec"] % 3600 // 60),
                h["sec"] % 60, h["kw"], h["text"]))
        # 按 gate 轮次分窗
        print("  -- 分窗（gate ab 轮次）--")
        for i, (ab, sec, head) in enumerate(marks):
            if sec is None:
                continue
            hi = marks[i + 1][1] if i + 1 < len(marks) and marks[i + 1][1] is not None else sec + 300.0
            seg = [h for h in hits if sec <= h["sec"] < hi]
            nre = [h for h in seg if h["kw"] in ("SkillService", "NullReferenceException")]
            dge = [h for h in seg if h["kw"] == "DealGameEnter"]
            uids = [RE_UID.search(h["text"]).group(1) for h in seg
                    if h["kw"] == "RoleInfoUpload" and RE_UID.search(h["text"])]
            print("     ab=%s [%.3f → %.3f] 关键行 %d · NRE %d · DealGameEnter %d · InitGame %d · roleUid=%s"
                  % (ab, sec, hi, len(seg), len(nre), len(dge),
                     len([h for h in seg if h["kw"] == "InitGame"]),
                     ",".join(uids) if uids else "无"))
    print("\n判据（主）：ab=2 窗口 NRE>0 且 ab=1 窗口 NRE==0 ⇒ handler 在跑 + A 成立（verified）")
    print("判据（副）：ab=1 窗口 roleUid=10001 而 ab=2 窗口 roleUid=0 ⇒ 同上（空体污染 playerUid，已知事实）")
    print("      两窗 NRE 都 0 且无任何 SkillService 行 ⇒ data 被跳过（tag=3 要重审，rejected）")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
