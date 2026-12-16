"""剧情块 ↔ 数据集 story_text：按「行序 ×（Dialog → Option0..7）」非空单元格建映射（只读）。

依据：块内实测 1 行 = 1 key（叙事行只有 Dialog；选项行才有 Option）。
      数据集（3217420）同一表 21,463 行、非空单元格 22,717 —— 与客户端行数相同，版本同一。
用法：
  py-run workspace:azupro/raw/azupro/tools/i18n_story_dsmap.py --probe 3000
  py-run workspace:azupro/raw/azupro/tools/i18n_story_dsmap.py --pairs --out _story_pairs_dsmap.txt
"""
import json
import os
import sys

sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\raw\azupro\tools')
from i18n_vstring_unappend import VPool  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

POOL = r'D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res\raw_base_package\sgxxa7se87k97fk2wumbma.r'
TABLE = r'D:\Mau\WorkSpace\azupro\raw\azupro\tables\Tables\story_text.json'
START_KEY = 1536083
START_ROW = 10000101
COLS = ['Dialog_Detail'] + ['Option%d' % i for i in range(8)]
OUTDIR = r'D:\Mau\WorkSpace\azupro\raw\azupro\tools'


def has_kana(s):
    for ch in s:
        o = ord(ch)
        if 0x3040 <= o <= 0x30FF or 0x31F0 <= o <= 0x31FF:
            return True
    return False


def kanji_set(s):
    out = set()
    for ch in s:
        o = ord(ch)
        if 0x3400 <= o <= 0x9FFF or 0xF900 <= o <= 0xFAFF:
            out.add(ch)
    return out


def overlap_probe(cells, pool, n):
    """对比 shift 0 / ±1 的「汉字重叠」均值：真对齐应当明显更高。"""
    import statistics
    stats = {0: [], 1: [], -1: [], 2: [], -2: []}
    for idx in range(n):
        jp0 = pool.read_key(START_KEY + idx)
        if not jp0:
            break
        kj = kanji_set(jp0)
        if not kj:
            continue
        for sh in (0, 1, -1, 2, -2):
            j = idx + sh
            if j < 0 or j >= len(cells):
                continue
            zh = cells[j][2]
            kz = kanji_set(zh)
            stats[sh].append(len(kj & kz) / float(len(kj)))
    for sh in (0, 1, -1, 2, -2):
        v = stats[sh]
        print('shift=%+d overlap_mean=%.3f median=%.3f n=%d'
              % (sh, statistics.mean(v) if v else -1, statistics.median(v) if v else -1, len(v)))
    return 0


def typetab():
    ds = json.load(open(TABLE, encoding='utf-8'))
    from collections import Counter
    tab = Counter()
    for r in ds:
        n = 0
        for col in COLS:
            if (r.get(col) or '').strip():
                n += 1
        tab[(r.get('Type'), n)] += 1
    print('Type × cells 分布（数据集）：')
    for k in sorted(tab, key=lambda x: (x[0], x[1])):
        print('  Type=%-3s cells=%-2d rows=%d' % (k[0], k[1], tab[k]))
    # 每 Type 的 cells 取值集合
    per = {}
    for (ty, n), cnt in tab.items():
        per.setdefault(ty, set()).add(n)
    print('per_type_cellset=%s' % {k: sorted(v) for k, v in sorted(per.items())})
    return 0


def main():
    a = sys.argv[1:]
    if '--typetab' in a:
        return typetab()
    probe = int(a[a.index('--probe') + 1]) if '--probe' in a else 0
    data = json.load(open(TABLE, encoding='utf-8'))
    rows = [r for r in data if r['id'] >= START_ROW]
    print('ds_rows_from_start=%d (ids %d..%d)'
          % (len(rows), rows[0]['id'], rows[-1]['id']))
    pool = VPool(POOL)
    cells = []
    for r in rows:
        for col in COLS:
            v = (r.get(col) or '').strip()
            if v:
                cells.append((r['id'], col, v))
    print('ds_cells=%d  (block start key=%d → 末 key=%d)'
          % (len(cells), START_KEY, START_KEY + len(cells) - 1))
    if '--dumpcells' in a:
        name = a[a.index('--dumpcells') + 1]
        op = os.path.join(r'D:\Mau\WorkSpace\azupro\raw\azupro\tools', name)
        with open(op, 'w', encoding='utf-8', newline='\n') as f:
            for idx, (rid, col, zh) in enumerate(cells):
                f.write(json.dumps({'key': idx, 't': zh}, ensure_ascii=False) + '\n')
        print('dumpcells=%s|cells=%d' % (op, len(cells)))
        return 0
    if '--dscells' in a:
        s = int(a[a.index('--dscells') + 1])
        cnt = int(a[a.index('--dscells') + 2])
        for idx in range(s, min(s + cnt, len(cells))):
            rid, col, zh = cells[idx]
            print('%6d row=%d %-13s zh=%r' % (idx, rid, col, zh[:40]))
        return 0
    if '--slice' in a:
        s = int(a[a.index('--slice') + 1])
        cnt = int(a[a.index('--slice') + 2])
        for idx in range(s, min(s + cnt, len(cells))):
            rid, col, zh = cells[idx]
            jp = pool.read_key(START_KEY + idx)
            print('%6d key=%d row=%d %-13s jp=%r | zh=%r'
                  % (idx, START_KEY + idx, rid, col, (jp or '')[:34], zh[:26]))
        return 0
    if '--overlap' in a:
        n = int(a[a.index('--overlap') + 1])
        return overlap_probe(cells, pool, n)
    kana_ok = 0
    jp_kana = 0
    zh_kana = 0
    none_at = -1
    printed = 0
    for idx, (rid, col, zh) in enumerate(cells):
        key = START_KEY + idx
        jp = pool.read_key(key)
        if jp is None:
            none_at = idx
            break
        ka = has_kana(jp)
        kb = has_kana(zh)
        jp_kana += 1 if ka else 0
        zh_kana += 1 if kb else 0
        if ka and not kb:
            kana_ok += 1
        if probe and printed < 16:
            print('%d key=%d row=%d %-13s jp=%r zh=%r'
                  % (idx, key, rid, col, jp[:36], zh[:26]))
            printed += 1
        if probe and idx == probe - 1:
            print('  ... probe stop at idx=%d' % idx)
            break
    print('checked=%d jp_kana=%d zh_kana=%d kana_ok=%d (%.1f%%) none_at=%d'
          % (len(cells) if none_at < 0 else none_at, jp_kana, zh_kana, kana_ok,
             100.0 * kana_ok / max(1, (len(cells) if none_at < 0 else none_at)), none_at))
    if '--pairs' in a:
        name = a[a.index('--out') + 1] if '--out' in a else '_story_pairs_dsmap.txt'
        op = os.path.join(OUTDIR, name)
        n = 0
        with open(op, 'w', encoding='utf-8', newline='\n') as f:
            for idx, (rid, col, zh) in enumerate(cells):
                jp = pool.read_key(START_KEY + idx)
                if not jp:
                    break
                f.write('%s\t%s\n' % (jp.replace('\n', '\\n'), zh.replace('\n', '\\n')))
                n += 1
        print('pairs_out=%s|lines=%d' % (op, n))
    return 0


if __name__ == '__main__':
    sys.exit(main())
