# -*- coding: utf-8 -*-
"""gen_dwmapi_def —— 从系统 dwmapi.dll 的导出表生成我们代理的 .def（序号契约对齐）。

为什么必须对齐序号：Windows loader 按**序号**匹配导入时只看序号，不看名字。
系统 `C:\\Windows\\System32\\dwmapi.dll` 的 Base=100、导出 103 项（100..202）；
我们的 Rust 代理默认 Base=1、44 项 → **全部错位**，任何按序号取 dwmapi 的模块
（加壳壳层重建 IAT 时就是这么取的）都会回「无法定位序数 N 于 dwmapi.dll」。

输出：`agent/dwmapi.def`
  具名项  → `<name> @<ordinal>`（我们 Rust 里有同名 `#[no_mangle]` 转发函数）
  无名项  → `zu_stub_<ordinal> @<ordinal> NONAME`（Rust 侧有空实现，只为占位）

用法：
  py-run workspace:azupro/raw/azupro/tools/gen_dwmapi_def.py [--sys C:/Windows/System32/dwmapi.dll]
                                                  [--out D:/Mau/WorkSpace/azupro/raw/azupro/agent/dwmapi.def]
                                                  [--src D:/Mau/WorkSpace/azupro/raw/azupro/agent/dwmapi_ui_mods.rs]
判据：回执 `OK|entries=<n>|named=<n>|stub=<n>|range=<lo>..<hi>`；`named` 必须等于 include 里的名字数。
"""
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import pefile  # noqa: E402

AGENT = r"D:\Mau\WorkSpace\azupro\raw\azupro\agent"


def rows_of(path):
    pe = pefile.PE(path, fast_load=True)
    pe.parse_data_directories(
        directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_EXPORT"]])
    exp = pe.DIRECTORY_ENTRY_EXPORT
    out = [(s.ordinal, (s.name or b"").decode("ascii", "replace")) for s in exp.symbols]
    pe.close()
    return exp.struct.Base, sorted(out)


def rust_names(src):
    """从 Rust 源码的 `fwds!( ... )` 块里取名字（决定哪些项用真名导出）。"""
    txt = open(src, encoding="utf-8", errors="replace").read()
    m = re.search(r"fwds!\(([^;]*?)\);", txt, re.S)
    if not m:
        return set()
    return {x.strip() for x in m.group(1).replace("\n", " ").split(",") if x.strip()}


def main(argv):
    def arg(name, default):
        return argv[argv.index(name) + 1] if name in argv else default

    sysdll = arg("--sys", r"C:\Windows\System32\dwmapi.dll")
    out = arg("--out", os.path.join(AGENT, "dwmapi.def"))
    src = arg("--src", os.path.join(AGENT, "dwmapi_ui_mods.rs"))

    base, rows = rows_of(sysdll)
    names = rust_names(src)
    lines = ["LIBRARY dwmapi", "EXPORTS"]
    named = stub = 0
    missing = []
    for ordn, name in rows:
        if name:
            if name in names:
                lines.append("    %s @%d" % (name, ordn))
                named += 1
            else:
                missing.append((ordn, name))
                lines.append("    %s @%d" % (name, ordn))
                named += 1
        else:
            lines.append("    zu_stub_%d @%d NONAME" % (ordn, ordn))
            stub += 1
    body = "\n".join(lines) + "\n"
    open(out, "w", encoding="utf-8", newline="\n").write(body)
    print("OK|entries=%d|named=%d|stub=%d|range=%d..%d|out=%s"
          % (named + stub, named, stub, rows[0][0], rows[-1][0], out))
    if missing:
        print("WARN|not_in_rust|%s（Rust 侧缺同名函数 -> 链接会报未定义；先补 fwds! 列表）"
              % ",".join(n for _, n in missing))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
