# -*- coding: utf-8 -*-
"""从 static 包的语言 CSV 生成 vstring pairs（`日文<TAB>中文`）。

来源：`_static_lang_local.csv`（`key,chs,cht,en,jp,kr`，从 `s_assets_resourcesassets_ui_staticpages`
里的 `updatableBuiltInLangString` dump 出来的本地副本）——**chs 列是官方简体中文**，是免费真值源。

为什么值得：登录 / 加载 / 设置 / 通用弹窗这批 UI 串的官方中文一直缺来源，只能靠跨版本配对猜（错配率高）；
CSV 的 chs 列直接给真值。

用法：py-run i18n_pairs_from_static.py [--out <path>]
判据：输出 `pairs=N skipped_empty=M skipped_same=K`；pairs 每行 `日文<TAB>中文`，日文不含 TAB。
"""
import csv
import os
import sys

SRC = r'D:\Mau\WorkSpace\azupro\raw\azupro\tools\_static_lang_local.csv'
OUT = r'D:\Mau\WorkSpace\azupro\raw\azupro\tools\_pairs_static_lang.txt'

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass


def main():
    out = OUT
    if '--out' in sys.argv:
        out = sys.argv[sys.argv.index('--out') + 1]
    with open(SRC, encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    pairs, empty, same, bad = [], 0, 0, 0
    for r in rows:
        jp = (r.get('jp') or '').strip()
        zh = (r.get('chs') or '').strip()
        if not jp:
            bad += 1
            continue
        if not zh:
            empty += 1
            continue
        if zh == jp:
            same += 1
            continue
        if '\t' in jp or '\n' in jp or '\t' in zh or '\n' in zh:
            bad += 1
            continue
        pairs.append((jp, zh))
    with open(out, 'w', encoding='utf-8') as f:
        for jp, zh in pairs:
            f.write('%s\t%s\n' % (jp, zh))
    print('rows=%d pairs=%d skipped_empty=%d skipped_same=%d skipped_bad=%d'
          % (len(rows), len(pairs), empty, same, bad))
    for jp, zh in pairs[:15]:
        print('  %s  ->  %s' % (jp, zh))
    print('OUT=%s' % out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
