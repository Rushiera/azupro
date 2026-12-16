"""三个外部补丁包的兼容性判定（只读）。

用途：给定本地日服客户端目录，逐文件比对 deployment-plan / payload / tables index，
输出「本机是原版 / 已打 / 版本不匹配 / 缺少文件」，作为「能不能装」的唯一判据。
不写任何文件。

用法：
  py-run workspace:azupro/raw/azupro/tools/pack_compat.py --pack-root <解出的补丁根> \
      --game-root <AZUPRO_JP> [--nofog-root <解出的反虚化根>] [--tables-root <解出的Tables根>]
"""
import argparse
import hashlib
import json
import os
import sys


def sha256(path, buf=1 << 20):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        while True:
            b = f.read(buf)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def state_of(path, src, tgt, prev):
    if not os.path.isfile(path):
        return 'MISSING', None, os.path.getsize(path) if False else None
    h = sha256(path)
    if h == tgt:
        return 'PATCHED', h, os.path.getsize(path)
    if h == src:
        return 'CLEAN', h, os.path.getsize(path)
    if h in prev:
        return 'OLD_PATCH', h, os.path.getsize(path)
    return 'VERSION_MISMATCH', h, os.path.getsize(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--stage-root', required=True, help='解出目录根（ASCII 路径）')
    ap.add_argument('--game-root', default=r'D:\SteamLibrary\Game\YostarGames\AZUPRO_JP')
    a = ap.parse_args()

    # 中文子目录名由 Python 自行发现，不经命令行（避开 ANSI 码页转码）
    def find_one(root, marker):
        for n in sorted(os.listdir(root)):
            p = os.path.join(root, n)
            if os.path.isdir(p) and os.path.exists(os.path.join(p, marker)):
                return p
        return ''

    a.pack_root = find_one(os.path.join(a.stage_root, 'hanhua_chs'), os.path.join('tools', 'deployment-plan.json'))
    a.nofog_root = os.path.join(a.stage_root, 'nofog_jp')
    a.tables_root = os.path.join(a.stage_root, 'Tables3217420', 'Tables')
    print('pack_root=%s\nnofog_root=%s\ntables_root=%s\ngame_root=%s\n'
          % (a.pack_root, a.nofog_root, a.tables_root, a.game_root))

    print('== 1. 汉化包（deployment-plan.json） ==')
    plan_path = os.path.join(a.pack_root, 'tools', 'deployment-plan.json')
    with open(plan_path, encoding='utf-8') as f:
        plan = json.load(f)
    print('pack_title=%s author=%s patch_revision=%s built_at=%s'
          % (plan.get('pack_title'), plan.get('author'), plan.get('patch_revision'), plan.get('built_at')))
    for g in plan.get('games', []):
        data = os.path.join(a.game_root, g['data_dir'])
        print('\n-- game %s  label=%s  声明版本=%s  exe=%s'
              % (g['id'], g.get('label'), g.get('version'), g.get('exe')))
        print('   exe 存在=%s  marker(%s) 存在=%s'
              % (os.path.isfile(os.path.join(a.game_root, g['exe'])),
                 g['marker_filter'],
                 os.path.isfile(os.path.join(data, g['marker_dir'], g['marker_filter']))))
        applied = clean = bad = 0
        for e in g['files']:
            p = os.path.join(data, e['relative_path'].replace('/', os.sep))
            st, h, size = state_of(p, e['source_sha256'], e['target_sha256'], e.get('previous_sha256') or [])
            if st == 'CLEAN':
                clean += 1
            elif st == 'PATCHED':
                applied += 1
            elif st in ('VERSION_MISMATCH', 'MISSING'):
                bad += 1
            print('   %-14s %-72s 期望size=%-10s 本地=%s'
                  % (st, e['relative_path'], e['size'], size if size is not None else '-'))
        print('   小结：原版 %d / 已汉化 %d / 不符 %d / 共 %d' % (clean, applied, bad, len(g['files'])))

    if a.nofog_root:
        print('\n== 2. 反虚化包 ==')
        base = os.path.join(a.nofog_root, '安装', 'AzurPromiliaJP_Data')
        gf = os.path.join(a.game_root, 'AzurPromiliaJP_Data')
        for rel in [
            r'StreamingAssets\.res\default_package\6ffhq8vxxcxhajv2smenba.r',
            r'StreamingAssets\.res\default_package\f4izs5z5g3dowxewfbsww.r',
            r'StreamingAssets\.res\default_package\vrvljtvqpritdz11tc6eg.r',
            r'.res\default_package\BundleFiles\vcnqp22wy61m2n1z1kyxrg.r',
        ]:
            src = os.path.join(base, rel)
            dst = os.path.join(gf, rel)
            s_ok = os.path.isfile(src)
            d_ok = os.path.isfile(dst)
            s_size = os.path.getsize(src) if s_ok else -1
            d_size = os.path.getsize(dst) if d_ok else -1
            same = (s_ok and d_ok and sha256(src) == sha256(dst))
            print('   payload=%s(%s B)  local=%s(%s B)  同内容=%s  %s'
                  % (s_ok, s_size, d_ok, d_size, same, rel))

    if a.tables_root:
        print('\n== 3. Tables ==')
        with open(os.path.join(a.tables_root, 'tables_index.json'), encoding='utf-8') as f:
            idx = json.load(f)
        print('   complete=%s  coreTables=%s  totalTables=%s  totalRows=%s  jsonBytes=%s'
              % (idx.get('complete'), idx.get('coreTables'), idx.get('totalTables'),
                 idx.get('totalRows'), idx.get('jsonBytes')))
        print('   packageVersions=%s' % json.dumps(idx.get('packageVersions'), ensure_ascii=False))
        print('   languagePartitions=%s' % json.dumps(idx.get('languagePartitions'), ensure_ascii=False))
        tdir = os.path.join(a.tables_root, 'Tables')
        files = [os.path.join(tdir, n) for n in os.listdir(tdir)]
        files = [p for p in files if p.endswith('.json')]
        total = sum(os.path.getsize(p) for p in files)
        print('   Tables/*.json = %d 件 · 实际合计 %s B（index 声明 %s）'
              % (len(files), total, idx.get('jsonBytes')))
        for name in ('scene_mode.json', 'world_borthpos.json', 'game.json'):
            p = os.path.join(tdir, name)
            if not os.path.isfile(p):
                print('   %s：缺失' % name)
                continue
            try:
                with open(p, encoding='utf-8') as f:
                    rows = json.load(f)
                sample = rows[:3] if isinstance(rows, list) else 'non-list'
                print('   %s：%d 行  head=%s' % (name, len(rows) if isinstance(rows, list) else -1,
                                                json.dumps(sample, ensure_ascii=False)[:300]))
            except Exception as ex:
                print('   %s：解析失败 %s' % (name, ex))
    return 0


if __name__ == '__main__':
    sys.exit(main())
