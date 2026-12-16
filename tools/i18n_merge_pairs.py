# -*- coding: utf-8 -*-
"""i18n_merge_pairs —— 把 `原文<TAB>译文` 并入热表 `run/i18n_live.json`（幂等）。

与 `k262_add_pairs.py` 的差别（k262 已并入 400+ 条历史 pairs，不动它）：
  · **原文含富文本标签时，值 = 译文原样**（不剥标签、不加括号）——
    `<color=#FFD013>芽吹の谷へ移動</color>` 必须保留标签，否则按钮着色丢失；
  · 无标签时延用现有形态：`译文（日文）`（括号里放**去标签**原文，防标签重影）。
  · 只写热表，不动池 / 客户端文件。

用法：
  py-run workspace:azupro/raw/azupro/tools/i18n_merge_pairs.py <pairs文件> [--table <i18n_live.json>] [--dry]

判据：打印 `added / same / bad / total`；写后 JSON 可解析；重跑同文件 `added=0`（幂等）。
"""
import io
import json
import os
import re
import sys

TAG_RE = re.compile(r'</?[A-Za-z][^>]*>')


def main(argv):
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass
    here = os.path.dirname(os.path.abspath(__file__))
    pairs_p = argv[1]
    table_p = os.path.join(here, '..', 'run', 'i18n_live.json')
    dry = False
    i = 2
    while i < len(argv):
        if argv[i] == '--table':
            table_p = argv[i + 1]; i += 2
        elif argv[i] == '--dry':
            dry = True; i += 1
        else:
            i += 1

    table = {}
    if os.path.exists(table_p):
        with io.open(table_p, encoding='utf-8') as f:
            table = json.load(f)
    before = len(table)

    added = same = bad = 0
    with io.open(pairs_p, encoding='utf-8') as f:
        for line in f:
            line = line.rstrip('\n')
            if not line.strip() or '\t' not in line:
                continue
            jp, zh = line.split('\t', 1)
            jp, zh = jp.strip(), zh.strip()
            if not jp or not zh:
                bad += 1
                continue
            if '<' in jp and '>' in jp:
                val = zh
            else:
                val = '%s（%s）' % (zh, TAG_RE.sub('', jp))
            if table.get(jp) == val:
                same += 1
            else:
                table[jp] = val
                added += 1

    print('MERGE|added=%d|same=%d|bad=%d|table_before=%d|table_after=%d|dry=%s'
          % (added, same, bad, before, len(table), dry))
    if not dry:
        with io.open(table_p, 'w', encoding='utf-8') as f:
            json.dump(table, f, ensure_ascii=False, indent=1, sort_keys=True)
            f.write('\n')
        # 回读自证
        with io.open(table_p, encoding='utf-8') as f:
            back = json.load(f)
        print('VERIFY|keys=%d|parse_ok=True' % (len(back),))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
