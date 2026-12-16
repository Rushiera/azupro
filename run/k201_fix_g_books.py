# -*- coding: utf-8 -*-
"""G 拆域后的收尾清理：去文件内 U+FEFF + 折叠重复的 `---` 分隔行。

为什么：原 G 有 5 处零宽字符挂在 `---` / `### 11.5` 前，切片后落在册中间；
主件新加的分隔符又与 §一 段尾的 `---` 重复。两处都是纯显示/检索问题，
按行清理，零内容改动。

用法：py-run workspace:azupro/raw/azupro/run/k201_fix_g_books.py [--dry]
"""
import io
import os
import sys

BASE = r"D:\Mau\CatCatBigParty\L3\azupro"


def files():
    out = [os.path.join(BASE, "G-观测面.md")]
    d = os.path.join(BASE, "G-观测面")
    for f in sorted(os.listdir(d)):
        if f.endswith(".md"):
            out.append(os.path.join(d, f))
    return out


def clean(raw):
    n_bom = raw.count("\ufeff")
    raw = raw.replace("\ufeff", "")
    lines = raw.split("\n")
    out = []
    n_dash = 0
    for ln in lines:
        if ln.strip() == "---":
            j = len(out) - 1
            while j >= 0 and out[j].strip() == "":
                j -= 1
            if j >= 0 and out[j].strip() == "---":
                n_dash += 1
                continue
        out.append(ln)
    return "\n".join(out), n_bom, n_dash


def main(argv):
    dry = "--dry" in argv
    for p in files():
        raw = io.open(p, encoding="utf-8").read()
        new, nb, nd = clean(raw)
        rel = os.path.relpath(p, BASE)
        print("FILE|%s|bom=%d|dup_dash=%d|%d->%d B" % (rel, nb, nd,
                                                        len(raw.encode("utf-8")),
                                                        len(new.encode("utf-8"))))
        if not dry and new != raw:
            io.open(p, "w", encoding="utf-8", newline="\n").write(new)
    if dry:
        print("DRY|no write")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
