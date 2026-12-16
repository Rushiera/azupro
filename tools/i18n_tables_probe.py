"""只读：看 tables 数据集的结构——索引、语言分区、文本表实际形态。"""
import json
import os
import sys

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

ROOT = r'D:\Mau\WorkSpace\azupro\raw\azupro\tables'
T = os.path.join(ROOT, 'Tables')


def head(name, n=2):
    p = os.path.join(T, name)
    if not os.path.isfile(p):
        print('MISSING %s' % name)
        return
    obj = json.load(open(p, encoding='utf-8'))
    print('\n== %s  type=%s' % (name, type(obj).__name__))
    if isinstance(obj, list):
        print('   rows=%d' % len(obj))
        for it in obj[:n]:
            print('   %s' % json.dumps(it, ensure_ascii=False)[:600])
    elif isinstance(obj, dict):
        print('   keys=%s' % list(obj.keys())[:20])
        print('   %s' % json.dumps(obj, ensure_ascii=False)[:800])


idx = os.path.join(ROOT, 'tables_index.json')
if os.path.isfile(idx):
    obj = json.load(open(idx, encoding='utf-8'))
    print('== tables_index.json  keys=%s' % list(obj.keys()))
    for k in ('complete', 'coreTables', 'totalTables', 'packageVersions'):
        if k in obj:
            print('   %s = %s' % (k, json.dumps(obj[k], ensure_ascii=False)[:300]))
    lp = obj.get('languagePartitions')
    if lp:
        print('   languagePartitions type=%s' % type(lp).__name__)
        print('   %s' % json.dumps(lp, ensure_ascii=False)[:1200])
    tabs = obj.get('tables')
    if isinstance(tabs, list):
        print('   tables[]=%d  first=%s' % (len(tabs), json.dumps(tabs[:3], ensure_ascii=False)[:400]))

for f in ('origin_text_common.json', 'task_text.json', 'story_text.json', 'origin_text.json'):
    head(f)

# 找任何文件名含 lang 的
print('\n== 文件名含 lang 的：')
for n in sorted(os.listdir(T)):
    if 'lang' in n.lower():
        print('   %s  %d B' % (n, os.path.getsize(os.path.join(T, n))))

# 数据集其它目录
print('\n== 根目录：')
for n in sorted(os.listdir(ROOT)):
    p = os.path.join(ROOT, n)
    print('   %-24s %s' % (n, 'dir' if os.path.isdir(p) else '%d B' % os.path.getsize(p)))
