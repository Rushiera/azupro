"""azupro CCBP 三面（L2 / L3 / Project）文档体量统计。

只读：遍历三处 .md，输出 路径 / 字节 / 行数 / H2 节数 / 修改时间，按面分组并按字节降序。
用途：整理前的体量核对（超线拆包 / 一次产物驻留 / 索引与磁盘对账）。
"""
import os
import sys
import time

ROOTS = [
    ("L2/Job/azupro", r"D:/Mau/CatCatBigParty/L2/Job/azupro"),
    ("L3/azupro", r"D:/Mau/CatCatBigParty/L3/azupro"),
    ("Project/azupro", r"D:/Mau/CatCatBigParty/Project/azupro"),
]

SKIP_DIR_NAMES = {"F-推理现场"}  # 单独统计，不混进主件体量


def stat_file(path):
    with open(path, "rb") as handle:
        raw = handle.read()
    text = raw.decode("utf-8", "replace")
    lines = text.count("\n") + (0 if text.endswith("\n") else 1) if text else 0
    h2 = sum(1 for line in text.split("\n") if line.startswith("## "))
    h3 = sum(1 for line in text.split("\n") if line.startswith("### "))
    return len(raw), lines, h2, h3, text


def main():
    out = sys.stdout
    for label, root in ROOTS:
        if not os.path.isdir(root):
            out.write("== %s == MISSING %s\n" % (label, root))
            continue
        rows = []
        note_dirs = 0
        note_files = 0
        note_bytes = 0
        for dirpath, dirnames, filenames in os.walk(root):
            rel_dir = os.path.relpath(dirpath, root).replace("\\", "/")
            top = rel_dir.split("/")[0]
            if top in SKIP_DIR_NAMES:
                dirnames[:] = []
                continue
            for name in filenames:
                if not name.endswith(".md"):
                    continue
                full = os.path.join(dirpath, name)
                rel = os.path.relpath(full, root).replace("\\", "/")
                size, lines, h2, h3, _text = stat_file(full)
                rows.append((size, lines, h2, h3, rel, os.path.getmtime(full)))
        # F-推理现场 单算
        note_root = os.path.join(root, "F-推理现场")
        note_dirs = 0
        if os.path.isdir(note_root):
            for dirpath, dirnames, filenames in os.walk(note_root):
                if dirpath != note_root:
                    note_dirs += 0  # 计数在下面按子目录数处理
                for name in filenames:
                    if name.endswith(".md"):
                        note_files += 1
                        note_bytes += os.path.getsize(os.path.join(dirpath, name))
            note_dirs = len([d for d in os.listdir(note_root)
                             if os.path.isdir(os.path.join(note_root, d))])
        rows.sort(reverse=True)
        total = sum(r[0] for r in rows)
        out.write("== %s == files=%d bytes=%d (%.1f KB)\n" % (label, len(rows), total, total / 1024.0))
        for size, lines, h2, h3, rel, mtime in rows:
            out.write("  %8d B %6d L  H2=%-3d H3=%-3d %s  (%s)\n" % (
                size, lines, h2, h3, rel, time.strftime("%m-%d %H:%M", time.localtime(mtime))))
        if note_files:
            out.write("  [F-推理现场] dirs=%d files=%d bytes=%d (%.1f KB)\n" % (
                note_dirs, note_files, note_bytes, note_bytes / 1024.0))


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    main()
