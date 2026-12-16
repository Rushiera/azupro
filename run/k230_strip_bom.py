# -*- coding: utf-8 -*-
"""k230_strip_bom.py — 去掉文本文件里的 U+FEFF（文件头 BOM 与正文零宽）。

为什么：`text-write` 新建的 md 带 UTF-8 BOM；CCBP 档案要求无 BOM
（BOM 会让首行匹配 / 分册切片 / 注入显示都出偏差，已踩过：`k201`）。

用法：
  py-run workspace:azupro/raw/azupro/run/k230_strip_bom.py <文件> [<文件>...] [--dry]

判据：退出后回读首个字符不是 U+FEFF；`--dry` 只报计数不写盘。
"""
import io
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def main(argv):
    dry = "--dry" in argv
    files = [a for a in argv[1:] if not a.startswith("--")]
    if not files:
        print("用法: k230_strip_bom.py <文件>... [--dry]")
        return 2
    for path in files:
        try:
            with io.open(path, encoding="utf-8", errors="replace") as f:
                raw = f.read()
        except Exception as e:  # noqa: BLE001
            print("ERR|%s|%s" % (path, e))
            continue
        n = raw.count("\ufeff")
        head = raw.startswith("\ufeff")
        if n == 0:
            print("CLEAN|%s|bom=0" % path)
            continue
        if dry:
            print("DRY|%s|bom=%d|head=%s" % (path, n, head))
            continue
        with io.open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(raw.replace("\ufeff", ""))
        with io.open(path, encoding="utf-8") as f:
            back = f.read()
        print("FIXED|%s|bom=%d|head_before=%s|head_after_bom=%s|bytes=%d" % (
            path, n, head, back.startswith("\ufeff"), len(back.encode("utf-8"))))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
