"""Tables 数据集只读统计（行数 / 抽样值 / 版本漂移核对）。"""
import json
import os
import sys

ROOT = os.path.join('D:\\Mau\\WorkSpace\\azupro\\raw\\azupro\\tables', 'Tables')
WANT = ['game', 'world_city', 'scene_mode', 'world_borthpos', 'hero', 'task',
        'game_events_novice', 'tutorial', 'guide_group', 'system_unlock',
        'hero_grade', 'formation', 'battle', 'home_building']


def rows(name):
    p = os.path.join(ROOT, name + '.json')
    if not os.path.isfile(p):
        return None
    with open(p, encoding='utf-8') as f:
        return json.load(f)


def main():
    idx = json.load(open(os.path.join(os.path.dirname(ROOT), 'tables_index.json'), encoding='utf-8'))
    print('index: totalTables=%s totalRows=%s' % (idx['totalTables'], idx['totalRows']))
    for n in WANT:
        r = rows(n)
        print('  %-22s %s' % (n, ('%d 行' % len(r)) if isinstance(r, list) else '缺失'))
    g = rows('game')
    for title in ('HOME_ID', 'WATER_MASK_IS_MASK_OPEN'):
        hit = [x for x in g if x.get('title') == title]
        print('game[%s] = %s' % (title, hit[:1]))
    b = rows('world_borthpos')
    for pid in (701001, 70102, 70101, 70001):
        hit = [x for x in b if x.get('id') == pid]
        print('world_borthpos[%s] = %s' % (pid, (hit[0]['borthPoint'] if hit else '无此 id')))
    sm = rows('scene_mode')
    print('scene_mode ids = %s' % [x['id'] for x in sm])
    return 0


if __name__ == '__main__':
    sys.exit(main())
