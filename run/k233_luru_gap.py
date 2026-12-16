# -*- coding: utf-8 -*-
"""k233_luru_gap.py — 协议覆盖矩阵：客户端实际发过什么 × LurukaPS 实现了什么 × 契约是什么。

三个数据源（都不猜）：
  1. `LurukaPS/configs/protocol.json` —— 全量协议表（id / name / req / rsp / desc）
  2. `LurukaPS/docs/coverage.json` —— 每条的 status（`registered-local` = 本地已实现处理）
  3. `azupro/run/gate_*.jsonl` —— 客户端**真的发过**的 msgId（我们当网关时的台账）

输出（落 `--out` JSON + stdout 摘要）：
  - `seen`：发过的 msgId 集合与次数
  - `seen_noimpl`：发过但 LurukaPS 未实现（status != registered-local）
  - `seen_impl`：发过且已实现
  - `impl_not_seen`：已实现但客户端没发过（潜在可测功能面）

用法：
  py-run workspace:azupro/raw/azupro/run/k233_luru_gap.py [--luru <目录>] [--gate-dir <目录>] [--out <json>]
"""
import glob
import io
import json
import os
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

LURU = r"D:\Mau\WorkSpace\azupro\raw\azupro\raw\external\LurukaPS-src\LurukaPS-main"
GATE_DIR = r"D:\Mau\WorkSpace\azupro\raw\azupro\run"
OUT = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\k233_luru_gap.json"

RE_MID = re.compile(r'"msgId":\s*(\d+)')


def load_protocol(luru):
    rows = json.load(io.open(os.path.join(luru, "configs", "protocol.json"), encoding="utf-8"))
    return {int(r["id"]): r for r in rows if "id" in r}


def load_status(luru):
    p = os.path.join(luru, "docs", "coverage.json")
    rows = json.load(io.open(p, encoding="utf-8"))
    out = {}
    for r in rows:
        try:
            out[int(r.get("id"))] = r.get("status") or ""
        except (TypeError, ValueError):
            continue
    return out


def scan_seen(gate_dir):
    seen = {}
    files = 0
    events = 0
    for p in sorted(glob.glob(os.path.join(gate_dir, "gate_*.jsonl"))):
        files += 1
        with io.open(p, encoding="utf-8", errors="replace") as f:
            for line in f:
                events += 1
                for m in RE_MID.finditer(line):
                    mid = int(m.group(1))
                    seen[mid] = seen.get(mid, 0) + 1
    return seen, files, events


def main(argv):
    luru = LURU
    gate_dir = GATE_DIR
    out = OUT
    i = 1
    while i < len(argv):
        if argv[i] == "--luru":
            luru = argv[i + 1]; i += 2
        elif argv[i] == "--gate-dir":
            gate_dir = argv[i + 1]; i += 2
        elif argv[i] == "--out":
            out = argv[i + 1]; i += 2
        else:
            i += 1

    proto = load_protocol(luru)
    status = load_status(luru)
    seen, files, events = scan_seen(gate_dir)

    reg = sorted(k for k, v in status.items() if v == "registered-local")
    seen_impl, seen_noimpl, seen_unknown = [], [], []
    for mid in sorted(seen):
        row = proto.get(mid)
        st = status.get(mid, "")
        item = {
            "id": mid, "count": seen[mid], "name": (row or {}).get("name", ""),
            "req": (row or {}).get("req", ""), "rsp": (row or {}).get("rsp", ""),
            "status": st, "in_protocol": row is not None,
        }
        if row is None:
            seen_unknown.append(item)
        elif st == "registered-local":
            seen_impl.append(item)
        else:
            seen_noimpl.append(item)

    impl_not_seen = [{"id": mid, "name": (proto.get(mid) or {}).get("name", ""),
                      "rsp": (proto.get(mid) or {}).get("rsp", "")} for mid in reg if mid not in seen]

    payload = {
        "source": {"luru": luru, "gate_dir": gate_dir, "gate_files": files, "gate_events": events},
        "protocol_rows": len(proto),
        "status_rows": len(status),
        "registered_local": len(reg),
        "seen_distinct": len(seen),
        "seen_impl": seen_impl,
        "seen_noimpl": seen_noimpl,
        "seen_unknown": seen_unknown,
        "impl_not_seen_count": len(impl_not_seen),
        "impl_not_seen": impl_not_seen,
    }
    with io.open(out, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)

    print("=== 协议覆盖矩阵 ===")
    print("protocol.json 行 = %d · coverage 行 = %d · registered-local = %d" % (
        len(proto), len(status), len(reg)))
    print("台账 = %d 份 / %d 事件 → 客户端发过 **%d** 个不同 msgId" % (files, events, len(seen)))
    print("  已实现 seen_impl=%d · 未实现 seen_noimpl=%d · 协议表外 seen_unknown=%d" % (
        len(seen_impl), len(seen_noimpl), len(seen_unknown)))
    print("  已实现但客户端没发过 = %d（潜在可测面）" % len(impl_not_seen))

    if seen_noimpl:
        print("\n--- 客户端发过但 LurukaPS 未实现（%d）---" % len(seen_noimpl))
        print("| id | 次数 | name | rsp | status |")
        print("|--:|--:|:--|:--|:--|")
        for it in sorted(seen_noimpl, key=lambda x: -x["count"]):
            print("| %d | %d | %s | %s | %s |" % (it["id"], it["count"], it["name"], it["rsp"], it["status"]))

    if seen_unknown:
        print("\n--- 台账里出现但 protocol.json 没有（%d）---" % len(seen_unknown))
        for it in sorted(seen_unknown, key=lambda x: -x["count"])[:40]:
            print("  %d × %d" % (it["id"], it["count"]))

    print("\nout=%s" % out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
