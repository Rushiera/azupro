# -*- coding: utf-8 -*-
"""k189_rva_owner.py — 给任意 RVA 找「所属方法」（按 dump.cs 方法起始 RVA 区间归属）。

用法:
  py-run workspace:azupro/raw/azupro/run/k189_rva_owner.py <dump.cs> --build <cache.json>
  py-run workspace:azupro/raw/azupro/run/k189_rva_owner.py --map <cache.json> --query <rvafile>

rvafile: 每行一个 RVA（0x...）；输出 `<caller> -> <method_rva> <method_name>`。

判据:
  - dump.cs 前置行 `// RVA: 0x... Offset:` 后紧跟的签名行即方法起点
  - 归属 = 最大的「方法起始 RVA <= caller」；超出最后方法则记 <none>
"""
import json
import re
import sys

RVA_LINE = re.compile(r"^\s*//\s*RVA:\s*0x([0-9A-Fa-f]+)\s+Offset:")


def build(dump_path, out_path):
    rows = []
    pending = None
    with open(dump_path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            m = RVA_LINE.match(line)
            if m:
                pending = int(m.group(1), 16)
                continue
            if pending is not None:
                s = line.strip()
                if not s or s.startswith("//") or s.startswith("["):
                    continue
                p = s.find("(")
                name = s[:p] if p > 0 else s
                rows.append((pending, name))
                pending = None
    rows.sort()
    # 去重（同一 RVA 多个签名，保留第一个）
    uniq = []
    last = None
    for r, n in rows:
        if r == last:
            continue
        uniq.append([r, n])
        last = r
    with open(out_path, "w", encoding="utf-8") as g:
        json.dump(uniq, g, ensure_ascii=False)
    print("methods=%d -> %s" % (len(uniq), out_path))


def query(map_path, q_path):
    rows = json.load(open(map_path, "r", encoding="utf-8"))
    starts = [r[0] for r in rows]
    import bisect
    n = 0
    for line in open(q_path, "r", encoding="utf-8"):
        s = line.strip()
        if not s:
            continue
        rva = int(s, 16) if s.lower().startswith("0x") else int(s, 16)
        i = bisect.bisect_right(starts, rva) - 1
        if i < 0:
            print("0x%X -> <none>" % rva)
        else:
            print("0x%X -> 0x%X %s" % (rva, rows[i][0], rows[i][1]))
        n += 1
    print("queried=%d" % n)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    if sys.argv[1] == "--map":
        query(sys.argv[2], sys.argv[4])
        return 0
    dump = sys.argv[1]
    i = sys.argv.index("--build")
    build(dump, sys.argv[i + 1])
    return 0


if __name__ == "__main__":
    sys.exit(main())
