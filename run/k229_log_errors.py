#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""k229_log_errors.py — MJLog 错误聚类（把「点不了」变成清单）。

用法：
  py-run workspace:azupro/raw/azupro/run/k229_log_errors.py <MJLog 路径> [--level Error] [--json <out.json>]

判据（写死在文件里，跑完不许改口径）：
  1. 每条 Error/Warning 行 = `[时分秒.毫秒][线程][级别]-[模块]-消息`（模块可缺省 ⇒ 记 `-`）
  2. 紧随其后的 `at X.Y (...)` 行取栈顶 1–3 帧，作为「谁抛的」
  3. 聚合键 = (级别, 模块, 异常类型, 消息首句去数字)；同一键只记一行，附计数 / 首末行号 / 样本行
  4. 输出按计数降序；`--json` 落全量（含首句原文与栈顶 3 帧）
  5. 判空：全文 0 条 Error 时打印 `NO_ERROR` 并 exit 0（不是失败）

为什么不用 grep：grep 只给行号，看不出「同一个错在几个页面/方法上复现」；
本脚本给的是「模块 × 异常 × 抛点」三维账，正对「哪里点不了」。
"""
import io
import json
import os
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

RE_HEAD = re.compile(r"^\[(\d\d:\d\d:\d\d\.\d+)\]\[(\d+)\]\[(\w+)\](?:[-](?:\[([^\]]*)\])?[-]?)?(.*)$")
RE_EXC = re.compile(r"([A-Za-z_][A-Za-z0-9_.+`]*(?:Exception|Error))")
RE_FRAME = re.compile(r"^\s+at\s+([^\s(]+)")
RE_NUM = re.compile(r"\d+")


def norm(msg, width=110):
    s = RE_NUM.sub("#", (msg or "").strip())
    return s[:width]


def main(argv):
    if len(argv) < 2:
        print("用法: k229_log_errors.py <MJLog 路径> [--level Error] [--json <out.json>]")
        return 2
    path = argv[1]
    level_filter = "Error"
    out_json = None
    i = 2
    while i < len(argv):
        if argv[i] == "--level" and i + 1 < len(argv):
            level_filter = argv[i + 1]
            i += 2
        elif argv[i] == "--json" and i + 1 < len(argv):
            out_json = argv[i + 1]
            i += 2
        else:
            i += 1
    if not os.path.exists(path):
        print("NOT_FOUND|%s" % path)
        return 2

    groups = {}
    total = 0
    lines = []
    hour_total = {}
    hour_lvl = {}
    with io.open(path, encoding="utf-8", errors="replace") as f:
        for idx, raw in enumerate(f, 1):
            s = raw.rstrip("\r\n")
            m = RE_HEAD.match(s)
            if not m:
                continue
            hh = m.group(1)[:2]
            lvl = m.group(3)
            hour_total[hh] = hour_total.get(hh, 0) + 1
            k2 = (hh, lvl)
            hour_lvl[k2] = hour_lvl.get(k2, 0) + 1
            if level_filter and lvl.lower() != level_filter.lower():
                continue
            module = m.group(4) or "-"
            msg = m.group(5) or ""
            total += 1
            lines.append((idx, s))
            exc = RE_EXC.search(msg)
            key = (lvl, module, exc.group(1) if exc else "-", norm(msg))
            g = groups.get(key)
            if g is None:
                groups[key] = g = {"count": 0, "first": idx, "last": idx,
                                   "t_first": m.group(1), "t_last": m.group(1),
                                   "msg": msg.strip()[:400], "frames": []}
            g["count"] += 1
            g["last"] = idx
            g["t_last"] = m.group(1)

    # 第二遍：给每个组抓栈顶帧（从末次出现往后看 12 行）
    if groups:
        want = {g["last"]: g for g in groups.values()}
        with io.open(path, encoding="utf-8", errors="replace") as f:
            cur = None
            budget = 0
            for idx, raw in enumerate(f, 1):
                if idx in want:
                    cur = want[idx]
                    budget = 12
                    continue
                if cur is None:
                    continue
                if budget <= 0:
                    cur = None
                    continue
                fm = RE_FRAME.match(raw)
                if fm:
                    name = fm.group(1)
                    if name not in cur["frames"]:
                        cur["frames"].append(name)
                    budget -= 1
                elif raw.strip() == "":
                    cur = None

    rows = sorted(groups.values(), key=lambda g: -g["count"])
    print("=== %s · %s=%d 组=%d ===" % (os.path.basename(path), level_filter, total, len(rows)))
    print("> 口径：模块/级别只取**行首** `[hh:mm:ss.mmm][thread][Level]-[模块]-`；栈行与续行不计"
          "（全文 grep 含 Error 字样的行会更多，两数不可直接比）。")
    if hour_total:
        print("")
        print("| 小时 | 行 | Error | Warning | Important |（行数 = 该小时全部带头的日志行；用来判「活跃时段」）")
        print("|:--|--:|--:|--:|--:|")
        for hh in sorted(hour_total):
            print("| %s | %d | %d | %d | %d |" % (
                hh, hour_total[hh], hour_lvl.get((hh, "Error"), 0),
                hour_lvl.get((hh, "Warning"), 0), hour_lvl.get((hh, "Important"), 0)))
    if not rows:
        print("NO_ERROR")
        return 0
    print("| 次 | 首行 | 末行 | 模块 | 异常 | 抛点(栈顶) | 消息 |")
    print("|--:|--:|--:|:--|:--|:--|:--|")
    for key, g in sorted(groups.items(), key=lambda kv: -kv[1]["count"]):
        lvl, module, exc, _ = key
        top = g["frames"][0] if g["frames"] else "-"
        msg = g["msg"].replace("|", "/")
        print("| %d | %d | %d | %s | %s | %s | %s |" % (
            g["count"], g["first"], g["last"], module, exc, top, msg))

    if out_json:
        payload = {
            "log": path,
            "level": level_filter,
            "total": total,
            "groups": [
                {"count": g["count"], "first": g["first"], "last": g["last"],
                 "t_first": g["t_first"], "t_last": g["t_last"],
                 "module": key[1], "exception": key[2],
                 "msg": g["msg"], "frames": g["frames"]}
                for key, g in sorted(groups.items(), key=lambda kv: -kv[1]["count"])
            ],
        }
        with io.open(out_json, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=1)
        print("\nout=%s" % out_json)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
