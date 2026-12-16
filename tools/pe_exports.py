# -*- coding: utf-8 -*-
"""pe_exports —— 打印 PE 的导出表（序号 → 名字），并与另一份 PE 做序号/名字对照。

用途：判「无法定位序数 N 于 X.dll」——看本 DLL 的导出序号是否与「被替代的原版」一致。
Windows loader 按序号匹配时只看序号，**不看名字**；序号区间不同就是结构性缺失。

用法：
  py-run workspace:azupro/raw/azupro/tools/pe_exports.py <target.pe>                  # 只列自己的导出
  py-run workspace:azupro/raw/azupro/tools/pe_exports.py <target.pe> --ref <orig.pe>  # 与原件对照

输出：
  EXP|<path>|base=<n>|named=<n>|ordinals=<min..max>
  E|<ordinal>|<name>
  D|<ordinal>|only_in_ref=<name>|      # 原件有、目标无（按序号）
  D|<ordinal>|only_in_target=<name>|
"""
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import pefile  # noqa: E402


def exports(path):
    pe = pefile.PE(path, fast_load=True)
    pe.parse_data_directories(
        directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_EXPORT"]])
    exp = getattr(pe, "DIRECTORY_ENTRY_EXPORT", None)
    base = 0
    rows = {}
    if exp:
        base = exp.struct.Base or 0
        for s in exp.symbols:
            rows[s.ordinal] = (s.name or b"").decode("ascii", "replace")
    pe.close()
    return base, rows


def dump(path, ref=None):
    base, rows = exports(path)
    ords = sorted(rows)
    print("EXP|%s|base=%d|named=%d|ordinals=%s"
          % (path, base, sum(1 for v in rows.values() if v),
             ("%d..%d" % (ords[0], ords[-1])) if ords else "-"))
    for o in ords:
        print("E|%d|%s" % (o, rows[o]))
    if not ref:
        return
    rb, rrows = exports(ref)
    print("REF|%s|base=%d|named=%d|ordinals=%s"
          % (ref, rb, sum(1 for v in rrows.values() if v),
             ("%d..%d" % (min(rrows), max(rrows))) if rrows else "-"))
    for o in sorted(set(rrows) - set(rows)):
        print("D|%d|only_in_ref=%s" % (o, rrows[o]))
    for o in sorted(set(rows) - set(rrows)):
        print("D|%d|only_in_target=%s" % (o, rows[o]))


def main(argv):
    args = [a for a in argv[1:]]
    ref = None
    if "--ref" in args:
        i = args.index("--ref")
        ref = args[i + 1]
        args = args[:i] + args[i + 2:]
    if not args:
        print("usage: pe-run <pe> [--ref <orig.pe>]")
        return 2
    dump(args[0], ref)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
