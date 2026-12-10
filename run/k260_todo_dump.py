# -*- coding: utf-8 -*-
"""k260 —— 导出「待翻」全集（与 `i18n_hotkey.py --report` 同一判据），供人工/批量补表。

输出：`run/_todo_jp.txt`（一行一条原文，UTF-8）+ 终端打印条数与全文。
判据：`is_translated` 或命中 `i18n_patterns.json` 的算已覆盖，其余进 TODO。
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import i18n_live as IL      # noqa: E402
import i18n_hotkey as HK    # noqa: E402

OUT = os.path.join(HERE, '_todo_jp.txt')


def main():
    table = HK.load_table()
    pats = HK.load_patterns()
    rows = []
    if os.path.exists(HK.SEEN):
        for line in open(HK.SEEN, encoding='utf-8'):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    rows.sort(key=lambda d: -d.get('n', 1))
    todo = [d for d in rows
            if not HK.is_translated(d['text'], table)
            and not any(IL.re.match(p['re'], d['text']) for p in pats if p.get('re'))]
    with open(OUT, 'w', encoding='utf-8') as f:
        for d in todo:
            f.write(d['text'].replace('\n', ' ') + '\n')
    print('TODO=%d|file=%s' % (len(todo), OUT))
    for d in todo:
        print('  n=%-3d %s' % (d.get('n', 1), d['text']))
    return 0


if __name__ == '__main__':
    sys.exit(main())
