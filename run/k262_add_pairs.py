# -*- coding: utf-8 -*-
"""k262 —— 把 `run/_todo_pairs.txt`（原文<TAB>译文）并入热表，并补 7 条数值型模式。

规则：
  · 值形态一律 `译文（日文）`；原文里带富文本标签时，括号里放**去标签**的日文（避免标签重影）。
  · 只写 `run/i18n_live.json`（热表）与 `run/i18n_patterns.json`（模式），不动池/客户端文件。
判据：`added / total / todo_after=0`，且 `--report` 的 TODO 清零。
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import i18n_live as IL      # noqa: E402
import i18n_hotkey as HK    # noqa: E402

PAIRS = os.path.join(HERE, '_todo_pairs.txt')
TABLE = os.path.join(HERE, 'i18n_live.json')
PATS = os.path.join(HERE, 'i18n_patterns.json')

NEW_PATTERNS = [
    {"re": r"^あと<color=(#[0-9a-fA-F]{6})>(\d+)</color>回観測すると、★5キャラクターを1人選べます。$",
     "rep": r"再观测 \2 次即可自选 1 名★5 角色。（あと\2回観測すると、★5キャラクターを1人選べます。）"},
    {"re": r"^<color=(#[0-9a-fA-F]{6})>(\d+)</color>回の観測で★4以上を必ず獲得$",
     "rep": r"\2 次观测内必得★4 以上（\2回の観測で★4以上を必ず獲得）"},
    {"re": r"^<color=(#[0-9a-fA-F]{6})>(\d+)</color>回の観測で★5キャラクターを必ず獲得$",
     "rep": r"\2 次观测内必得★5 角色（\2回の観測で★5キャラクターを必ず獲得）"},
    {"re": r"^<color=(#[0-9a-fA-F]{6})>(\d+)</color>回観測すると終了します。$",
     "rep": r"再观测 \2 次即结束。（\2回観測すると終了します。）"},
    {"re": r"^恒常観測で(\d+)回観測すると、以下のキャラクターから1名を指定してチームに加入させることができます。$",
     "rep": r"常驻观测累计 \1 次后，可从以下角色中指定 1 名加入队伍。（恒常観測で\1回観測すると、以下のキャラクターから1名を指定してチームに加入させることができます。）"},
    {"re": r"^契約の残り日数（累計）：(\d+)日$",
     "rep": r"契约剩余天数（累计）：\1 天"},
    {"re": r"^Lv\.(\d+)見聞の証$",
     "rep": r"Lv.\1 见闻之证"},
]


def strip_tags(s):
    return re.sub(r'<[^>]*>', '', s)


def main():
    table = HK.load_table()
    before = len(table)
    added = 0
    bad = 0
    for line in open(PAIRS, encoding='utf-8'):
        line = line.rstrip('\n')
        if not line.strip() or '\t' not in line:
            continue
        jp, zh = line.split('\t', 1)
        jp, zh = jp.strip(), zh.strip()
        if not jp or not zh:
            bad += 1
            continue
        jp_for_paren = strip_tags(jp)
        val = '%s（%s）' % (zh, jp_for_paren)
        if table.get(jp) != val:
            table[jp] = val
            added += 1
    with open(TABLE, 'w', encoding='utf-8') as f:
        json.dump(table, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write('\n')
    print('PAIRS|added=%d|bad=%d|table_before=%d|table_after=%d'
          % (added, bad, before, len(table)))

    try:
        pats = json.load(open(PATS, encoding='utf-8'))
    except Exception:
        pats = []
    have = {p.get('re') for p in pats}
    pat_added = 0
    for p in NEW_PATTERNS:
        if p['re'] not in have:
            pats.append(p)
            pat_added += 1
    with open(PATS, 'w', encoding='utf-8') as f:
        json.dump(pats, f, ensure_ascii=False, indent=1)
        f.write('\n')
    print('PATTERNS|added=%d|total=%d' % (pat_added, len(pats)))

    items = IL.scan() or []
    pairs, miss = IL.build_pairs(items, table)
    print('DRYRUN|texts=%d|hit=%d|miss=%d' % (len(items), len(pairs), len(miss)))
    for s in miss[:10]:
        print('  MISS %r' % (s,))
    return 0


if __name__ == '__main__':
    sys.exit(main())
