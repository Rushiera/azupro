# -*- coding: utf-8 -*-
"""k235_log_modules.py — MJLog 业务面分布：谁被访问、谁在报错。

为什么：k229 只聚类 Error/Warning 的「异常与抛点」，看不出**业务面的比例**。
本脚本按日志自带的 `-[模块]-` 标签做「模块 × 级别」矩阵，一眼看出：
  - 哪些系统这次真的被跑到了（行多 = 在活动）
  - 哪些系统在报错（Error/Warning 占比高）
  - 哪些 Important 事件是「阶段里程碑」（进场景 / 切图 / 战斗）

用法：
  py-run workspace:azupro/raw/azupro/run/k235_log_modules.py <MJLog> [--top 40] [--module 任务]

判据：
  1. 模块名取 `][级别]-[模块]-` 段；无模块名的记 `-`
  2. 每模块给 行数 / Error / Warning / Important
  3. `--module X` 时把该模块的 Important 前 30 行原文打出来（看流程，不猜）
"""
import io
import re
import sys
from collections import defaultdict

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

RE = re.compile(r"^\[(\d\d:\d\d:\d\d\.\d+)\]\[(\d+)\]\[(\w+)\](?:[-]\[([^\]]*)\][-])?(.*)$")


def main(argv):
    if len(argv) < 2:
        print("用法: k235_log_modules.py <MJLog> [--top N] [--module X]")
        return 2
    path = argv[1]
    top = 40
    only = None
    i = 2
    while i < len(argv):
        if argv[i] == "--top":
            top = int(argv[i + 1]); i += 2
        elif argv[i] == "--module":
            only = argv[i + 1]; i += 2
        else:
            i += 1

    stats = defaultdict(lambda: {"n": 0, "Error": 0, "Warning": 0, "Important": 0, "Info": 0})
    samples = defaultdict(list)
    patterns = defaultdict(lambda: defaultdict(int))
    num = re.compile(r"\d+")
    total = 0
    with io.open(path, encoding="utf-8", errors="replace") as f:
        for raw in f:
            total += 1
            m = RE.match(raw.rstrip("\r\n"))
            if not m:
                continue
            lvl = m.group(3)
            module = m.group(4) or "-"
            s = stats[module]
            s["n"] += 1
            if lvl in s:
                s[lvl] += 1
            patterns[module][num.sub("N", (m.group(5) or "")[:160])] += 1
            if only and module == only and lvl == "Important" and len(samples[module]) < 30:
                samples[module].append(m.group(1) + " " + (m.group(5) or "")[:180])

    rows = sorted(stats.items(), key=lambda kv: -kv[1]["n"])[:top]
    print("=== %s · 总行 %d · 模块 %d（列前 %d）===" % (path.split("/")[-1], total, len(stats), len(rows)))
    print("| 模块 | 行 | Error | Warning | Important | Info | 去重模式 | 最大单模式 |")
    print("|:--|--:|--:|--:|--:|--:|--:|--:|")
    for name, s in rows:
        pats = patterns.get(name) or {}
        top_pat = max(pats.values()) if pats else 0
        share = (100.0 * top_pat / s["n"]) if s["n"] else 0.0
        print("| %s | %d | %d | %d | %d | %d | %d | %.0f%% |" % (
            name, s["n"], s["Error"], s["Warning"], s["Important"], s["Info"], len(pats), share))
    print("")
    print("> 读法：`去重模式` = 数字/hex 归一化后的不同消息条数；`最大单模式` ≥ 90%% ⇒ 该模块是单条 tick 日志刷屏，"
          "不能用原始行数判「系统活动量」——先按模式去重再看（判据来源：2026-12-11 `task 106010 node 199` 115,487 行同模式）。")

    if only:
        print("\n--- %s · Important 样本（前 30）---" % only)
        for line in samples.get(only, []):
            print("  " + line)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
