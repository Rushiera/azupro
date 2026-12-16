"""只读：在 2264 张表里找「UI / 文本」相关表，并看几张候选表的字段与样本。"""
import json
import os
import sys

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

ROOT = r'D:\Mau\WorkSpace\azupro\raw\azupro\tables'
T = os.path.join(ROOT, 'Tables')
idx = json.load(open(os.path.join(ROOT, 'tables_index.json'), encoding='utf-8'))
tabs = idx['tables']

KW = ('ui', 'text', 'lang', 'word', 'string', 'tip', 'menu', 'hud', 'system', 'guide', 'notice', 'help', 'title', 'name', 'desc')

hit = [t for t in tabs if any(k in t['name'].lower() for k in KW)]
print('=== 名字命中关键词的表 %d / %d' % (len(hit), len(tabs)))
for t in hit:
    print('  %-34s rows=%-7d cols=%-3d section=%s' % (t['name'], t['rows'], t['columns'], t.get('section')))

# 看几张高价值表
def show(name, n=2):
    p = os.path.join(T, name + '.json')
    if not os.path.isfile(p):
        print('MISSING %s' % name)
        return
    rows = json.load(open(p, encoding='utf-8'))
    print('\n== %s rows=%d' % (name, len(rows) if isinstance(rows, list) else -1))
    if isinstance(rows, list):
        for r in rows[:n]:
            print('   %s' % json.dumps(r, ensure_ascii=False)[:700])

for name in ('ui_text', 'text_common', 'lang_common', 'system_text', 'tips', 'notice', 'task', 'guide_group', 'system_unlock'):
    show(name)

# 全表名里找「含中文值」最多的表（抽样 357 个 chs 分区表）
print('\n=== 所有 section 分布：')
from collections import Counter
print(Counter(t.get('section') for t in tabs))
