# -*- coding: utf-8 -*-
"""i18n_add_patterns —— 往 `run/i18n_patterns.json` 追加数值型替换模式（幂等，按 `re` 去重）。

用法：py-run workspace:azupro/raw/azupro/tools/i18n_add_patterns.py [--pats <json>] [--dry]

判据：打印 added / same / total；写后 JSON 可解析；重跑 added=0。
形态：rep 里用 `\\1` 回指；不强行带日文括号（这些是数值型 UI 提示，括号只会挤屏）。
"""
import io
import json
import os
import sys

NEW = [
    {"re": r"^キボの満腹度\+(\d+)$", "rep": r"奇波饱食度+\1"},
    {"re": r"^チーム全体の回復効果([\d.]+)%上昇（効果時間：(\d+)秒）$", "rep": r"全队回复效果提升\1%（持续\2秒）"},
    {"re": r"^ランクアップ確率：<color=(#[0-9a-fA-F]{6})>無</color>$", "rep": r"升阶概率：<color=\1>无</color>"},
    {"re": r"^(\d+)秒以内にクリア$", "rep": r"\1秒内通关"},
    {"re": r"^本日の購入制限：(\d+)$", "rep": r"今日购买上限：\1"},
    {"re": r"^敵ウェーブ突破 (\d+)/(\d+)$", "rep": r"敌方波次突破 \1/\2"},
    {"re": r"^エリート挑戦【(\d+)/(\d+)】$", "rep": r"精英挑战【\1/\2】"},
    {"re": r"^撮影スポット【(\d+)/(\d+)】$", "rep": r"摄影点【\1/\2】"},
]


def main(argv):
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass
    here = os.path.dirname(os.path.abspath(__file__))
    pats_p = os.path.join(here, '..', 'run', 'i18n_patterns.json')
    dry = False
    i = 1
    while i < len(argv):
        if argv[i] == '--pats':
            pats_p = argv[i + 1]; i += 2
        elif argv[i] == '--dry':
            dry = True; i += 1
        else:
            i += 1
    try:
        with io.open(pats_p, encoding='utf-8') as f:
            pats = json.load(f)
    except Exception:
        pats = []
    have = {p.get('re') for p in pats}
    added = 0
    for p in NEW:
        if p['re'] not in have:
            pats.append(p)
            added += 1
    print('PATTERNS|added=%d|total=%d|dry=%s' % (added, len(pats), dry))
    if not dry:
        with io.open(pats_p, 'w', encoding='utf-8') as f:
            json.dump(pats, f, ensure_ascii=False, indent=1)
            f.write('\n')
        with io.open(pats_p, encoding='utf-8') as f:
            back = json.load(f)
        print('VERIFY|n=%d|parse_ok=True' % (len(back),))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
