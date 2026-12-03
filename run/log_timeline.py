# -*- coding: utf-8 -*-
"""客户端日志时间线：每份 MJLog 只打关键标记的首次时刻与计数。

用法：py-run log_timeline.py <log_dir> [glob]

标记顺序即登录链顺序；同一份日志里重复出现说明客户端在重试循环。
"""
import os
import sys
import glob

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

d = sys.argv[1]
pat = sys.argv[2] if len(sys.argv) > 2 else "MJLog_2026_1203_*.log"

MARK = [
    ("FsmUpdaterDone", "updater"),
    ("PatchV1 ZoneID", "patch_req"),
    ("Patch维护完成", "patch_done"),
    ("force_upgrade", "force_upgrade"),
    ("Start EnterGame", "entergame"),
    ("KCP] login line timeout", "kcp_timeout"),
    ("协议 5014 解析失败", "5014_parse_err"),
    ("UnPackPacket error", "unpack_err"),
    ("5014 seqNo", "5014_noreply"),
    ("pagePlatformLogin", "page_platformlogin"),
    ("pageNetCommonTip", "page_nettip"),
]


def ts(line):
    if line.startswith("["):
        return line[1:13]
    return "?"


files = sorted(glob.glob(os.path.join(d, pat)))
print("dir=%s files=%d" % (d, len(files)))
for f in files:
    lines = open(f, encoding="utf-8", errors="replace").read().splitlines()
    stat = {}
    for ln in lines:
        for needle, key in MARK:
            if needle in ln:
                s = stat.setdefault(key, [0, ts(ln), ts(ln)])
                s[0] += 1
                s[2] = ts(ln)
    order = [k for _, k in MARK if k in stat]
    name = os.path.basename(f)
    if not order:
        print("%s | lines=%d | (no marker)" % (name, len(lines)))
        continue
    parts = []
    for k in order:
        n, first, last = stat[k]
        parts.append("%s x%d @%s..%s" % (k, n, first, last))
    print("%s | lines=%d | %s" % (name, len(lines), " | ".join(parts)))
