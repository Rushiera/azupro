# -*- coding: utf-8 -*-
"""k168_judge_round.py —— 一轮场景链的日志判据（只读；给显式 MJLog 路径，不取「最新」）。

为什么存在：`最新 MJLog` 是已登记的假信号（ctime 旧日志 mtime 可能更晚），
而 #118 的判据要逐条可复跑：Task Exception / Lua 编队 / SceneReady / sceneMode / 解析失败。

用法：
  py-run workspace:azupro/raw/azupro/run/k168_judge_round.py "D:\\SteamLibrary\\Game\\YostarGames\\AZUPRO_JP\\PersistentDataPath\\Log\\MJLog_2026_1205_0055_01.log"
"""
import re
import sys

PATTERNS = [
    ("task_exception", r"\[GameFlow\] Task Exception", 0),
    ("lua_playerManager", r"playerManager\.lua", 0),
    ("lua_setMainControl", r"setMainControlEntityId", 0),
    ("sceneReady", r"SceneReady scene=", 1),
    ("sceneMode_missing", r"sceneMode不存在", 0),
    ("proto_parse_fail", r"解析失败", 0),
    ("collider_scene", r"\[Collider\]-场景：", 1),
    ("artReplay", r"ArtReplay scene=", 1),
    ("client_perf", r"client_performance", 1),
    ("formation", r"Formation|LoadPlayerTask|LoadFormation", 1),
]
SHOW = ("task_exception", "lua_playerManager", "lua_setMainControl", "sceneReady",
        "sceneMode_missing", "proto_parse_fail", "collider_scene")


def main(argv):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    if len(argv) < 2:
        print("usage: k168_judge_round.py <MJLog path>")
        return 2
    path = argv[1]
    comp = {k: re.compile(p) for k, p, _ in PATTERNS}
    cnt = {k: 0 for k, _, _ in PATTERNS}
    first = {}
    last = {}
    samples = {k: [] for k in cnt}
    n = 0
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for n, line in enumerate(f, 1):
            for k, rx in comp.items():
                if rx.search(line):
                    cnt[k] += 1
                    first.setdefault(k, n)
                    last[k] = n
                    if k in SHOW and len(samples[k]) < 3:
                        samples[k].append("%d: %s" % (n, line.strip()[:220]))
    print("file=%s lines=%d" % (path, n))
    bad = 0
    for k, _, want in PATTERNS:
        ok = (cnt[k] >= want) if want == 1 else (cnt[k] == 0)
        bad += 0 if ok else 1
        print("  %-20s count=%-4d want=%s %s first=%s last=%s"
              % (k, cnt[k], ("≥1" if want == 1 else "0"), "OK " if ok else "FAIL",
                 first.get(k, "-"), last.get(k, "-")))
    for k in SHOW:
        for s in samples[k][:2]:
            print("    [%s] %s" % (k, s))
    print("VERDICT=%s（FAIL=%d）" % ("PASS" if bad == 0 else "FAIL", bad))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
