"""proto_names.py — 把 msgId 列表翻成协议名（读 LurukaPS coverage.json）。

用法：py-run run/proto_names.py 5983,6117,6115,11030
判据：每个 id 命中一行；未登记打印 MISS。
"""
import io
import json
import os
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

COV = "D:/Mau/WorkSpace/azupro/raw/azupro/raw/external/LurukaPS-coverage.json"


def main(argv):
    if len(argv) < 2:
        print("usage: proto_names.py <id,id,...>")
        return 2
    want = [x.strip() for x in argv[1].split(",") if x.strip()]
    with open(COV, "r", encoding="utf-8") as f:
        rows = json.load(f)
    if isinstance(rows, dict):
        rows = rows.get("protocols") or rows.get("rows") or []
    by = {}
    for r in rows:
        try:
            by[int(r.get("id"))] = r
        except (TypeError, ValueError):
            continue
    for w in want:
        try:
            rid = int(w)
        except ValueError:
            print("%-8s INVALID" % w)
            continue
        r = by.get(rid)
        if not r:
            print("%-8s MISS" % w)
            continue
        print("%-8s %-40s req=%-34s rsp=%-34s %s"
              % (rid, r.get("name", ""), r.get("req", ""), r.get("rsp", ""), r.get("status", "")))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
