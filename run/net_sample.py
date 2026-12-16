# -*- coding: utf-8 -*-
"""采样：反复跑 netstat -ano，记录目标 pid 的 TCP/UDP 端点与任何 32001 相关行。
用法：python net_sample.py <pid> <seconds>
输出：D:\\Mau\\WorkSpace\\azupro\\raw\\azupro\\run\\net_sample.txt
"""
import datetime
import subprocess
import sys
import time

OUT = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\net_sample.txt"


def snap(pid):
    try:
        r = subprocess.run(
            ["netstat", "-ano"], capture_output=True, text=True, encoding="mbcs",
            errors="replace", timeout=20,
        )
    except Exception as e:
        return ["ERR %s" % e]
    rows = []
    for line in (r.stdout or "").splitlines():
        parts = line.split()
        if len(parts) < 4:
            continue
        if parts[-1] == str(pid) or "32001" in line:
            rows.append(" ".join(parts))
    return rows


def main():
    pid = int(sys.argv[1])
    secs = int(sys.argv[2]) if len(sys.argv) > 2 else 120
    last = None
    t0 = time.time()
    with open(OUT, "w", encoding="utf-8") as f:
        while time.time() - t0 < secs:
            rows = snap(pid)
            cur = tuple(rows)
            if cur != last:
                f.write("\n[%s] pid=%d changed\n" % (
                    datetime.datetime.now().isoformat(timespec="seconds"), pid))
                for r in rows:
                    f.write("   %s\n" % r)
                f.flush()
                last = cur
            time.sleep(2)
    print("done -> %s" % OUT)


if __name__ == "__main__":
    main()
