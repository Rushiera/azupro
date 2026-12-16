# -*- coding: utf-8 -*-
"""pe_ordinal —— 列出 PE 的「按序号导入」项，并核对目标 DLL 是否真有该序数导出。

为什么需要它：游戏启动时弹「无法定位序数 N 于 XXX.dll」——要么本 PE 按序号导入、
目标 DLL 没有该序数；要么别人按序号取我们的导出、我们没有。两种都要能一次看清。

用法：
  py-run workspace:azupro/raw/azupro/tools/pe_ordinal.py <pe1> [<pe2> ...] [--sysdir C:/Windows/System32]

输出（行式，便于 grep）：
  PE|<path>|machine=<x>|imports=<n>
  IMP|<dll>|items=<n>|by_name=<n>|by_ordinal=<n>
  ORD|<dll>|#<n>|target=<解析到的文件>|has=<yes|no>
  EXP|<path>|named=<n>|ordinals=<min..max>|nth=<n>
  SELF|ok|err=<msg>

判据：出现 `ORD|#n|has=no` ⇒ 该 PE 引用了目标 DLL 不存在的序数（这就是弹框来源）。
"""
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import pefile  # noqa: E402


def sysdir(argv):
    if "--sysdir" in argv:
        return argv[argv.index("--sysdir") + 1]
    return r"C:\Windows\System32"


def find_dll(name, sysdir_path, near):
    """按「先同目录、再 System32」找导入目标（与加载器顺序近似）。"""
    base = os.path.basename(name)
    cands = [os.path.join(near, base), os.path.join(sysdir_path, base)]
    for c in cands:
        if os.path.exists(c):
            return c
    return ""


def export_ordinals(path):
    try:
        pe = pefile.PE(path, fast_load=True)
        pe.parse_data_directories(
            directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_EXPORT"]])
        exp = getattr(pe, "DIRECTORY_ENTRY_EXPORT", None)
        if not exp:
            pe.close()
            return None, []
        rows = [(s.ordinal, (s.name or b"").decode("ascii", "replace"))
                for s in exp.symbols]
        pe.close()
        return exp.name.decode("ascii", "replace") if exp.name else "", rows
    except Exception as exc:  # noqa: BLE001
        return None, [(-1, "ERR:%r" % (exc,))]


def dump_imports(path, sd):
    pe = pefile.PE(path)
    near = os.path.dirname(os.path.abspath(path))
    print("PE|%s|machine=%#x|imports=%d" %
          (path, pe.FILE_HEADER.Machine, len(getattr(pe, "DIRECTORY_ENTRY_IMPORT", []) or [])))
    for imp in getattr(pe, "DIRECTORY_ENTRY_IMPORT", []) or []:
        dll = imp.dll.decode("ascii", "replace")
        by_name = [i for i in imp.imports if i.name]
        by_ord = [i for i in imp.imports if not i.name]
        print("IMP|%s|items=%d|by_name=%d|by_ordinal=%d"
              % (dll, len(imp.imports), len(by_name), len(by_ord)))
        if by_ord:
            tgt = find_dll(dll, sd, near)
            _, rows = export_ordinals(tgt) if tgt else (None, [])
            have = {o for o, _ in rows}
            for i in by_ord:
                print("ORD|%s|#%d|target=%s|has=%s"
                      % (dll, i.ordinal, tgt or "(not found)",
                         "yes" if i.ordinal in have else "no"))
    # 自身导出（判「别人按序号取我们」是否可能对上）
    name, rows = export_ordinals(path)
    good = [(o, n) for o, n in rows if o > 0]
    if good:
        ords = sorted(o for o, _ in good)
        print("EXP|%s|named=%d|ordinals=%d..%d|nth=%d"
              % (path, len([1 for _, n in good if n]), ords[0], ords[-1], len(good)))
    else:
        print("EXP|%s|named=0|no_export_table" % path)
    pe.close()


def main(argv):
    args = [a for a in argv[1:] if not a.startswith("--")]
    skip = []
    for i, a in enumerate(argv[1:], 1):
        if argv[i - 1] == "--sysdir":
            skip.append(a)
    args = [a for a in args if a not in skip]
    sd = sysdir(argv)
    for a in args:
        try:
            dump_imports(a, sd)
        except Exception as exc:  # noqa: BLE001
            print("SELF|err|%s|%r" % (a, exc))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
