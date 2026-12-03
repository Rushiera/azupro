# -*- coding: utf-8 -*-
"""等 gate 日志出现首个 UDP（或超时）：python wait_udp.py <jsonl> <wait_sec> [start_offset]

为什么：客户端到 gate 的时延 14–81 s（1/4 卡在 pagePlatformLogin），固定 sleep 既慢又不可靠。
判据：打印首个 `"ev": "udp"` 行（含 ts/sn/una/plen）或 NO_UDP + 已等秒数。
"""
import os
import sys
import time


def main() -> int:
    if len(sys.argv) < 3:
        print("usage: wait_udp.py <jsonl> <wait_sec> [start_offset]")
        return 2
    path = sys.argv[1]
    wait = float(sys.argv[2])
    off = int(sys.argv[3]) if len(sys.argv) > 3 else 0
    if off == 0 and os.path.exists(path):
        off = os.path.getsize(path)
    t0 = time.time()
    buf = ""
    while time.time() - t0 < wait:
        if os.path.exists(path):
            size = os.path.getsize(path)
            if size > off:
                with open(path, "r", encoding="utf-8", errors="replace") as f:
                    f.seek(off)
                    chunk = f.read()
                    off = f.tell()
                buf += chunk
                lines = [ln for ln in buf.splitlines() if '"ev": "udp"' in ln]
                if lines:
                    print("UDP_AT=%.1fs" % (time.time() - t0))
                    for ln in lines[:3]:
                        print(ln[:400])
                    return 0
        time.sleep(0.5)
    print("NO_UDP waited=%.0fs" % (time.time() - t0))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
