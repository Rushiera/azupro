# -*- coding: utf-8 -*-
"""等 Player.log 出现指定正则（只扫本次调用开始后的新行）：wait_log.py <regex> [timeoutSec]"""
import sys, time, re

P = r"C:\Users\e-hen\AppData\LocalLow\YostarJP\AzurPromiliaJP\Player.log"
pat = re.compile(sys.argv[1])
tmo = int(sys.argv[2]) if len(sys.argv) > 2 else 120


def read_lines():
    with open(P, "r", encoding="utf-8", errors="replace") as f:
        return f.readlines()


start = len(read_lines())
t0 = time.time()
while time.time() - t0 < tmo:
    lines = read_lines()
    for i in range(start, len(lines)):
        if pat.search(lines[i]):
            print("HIT line=%d %s" % (i + 1, lines[i].rstrip()[:200]))
            sys.exit(0)
    time.sleep(0.4)
print("NO_HIT waited=%ds start=%d" % (tmo, start))
sys.exit(1)
