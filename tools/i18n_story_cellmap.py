"""story_text 单元格 ↔ 池文本块：按「行 id + 字段」精确建映射（只读）。

思路（2026-12-10 本轮）：
  客户端 `story_text` 表的文本列（Dialog_Detail / Option0..7）存的是 VString key，
  解出来是 ASCII 复合 id = (row_id << 32) | field_offset（Speaker 768 / Dialog 1024 / Option0 1536 …步长 512）。
  池内文本块按 **行序 ×（Dialog → Option0..7）** 连续排列，起点 key 1,536,083（row 10000101 Dialog）。

  于是：第 idx 个非空单元格 → 池 key = 1,536,083 + idx；
  中文 = `tables/Tables/story_text.json`（3217420 数据集）同 (row_id, 列名) 的值。

用法：
  py-run workspace:azupro/raw/azupro/tools/i18n_story_cellmap.py --probe 2000
  py-run workspace:azupro/raw/azupro/tools/i18n_story_cellmap.py --map            # 全量校验 + 落 _story_cellmap.tsv
  py-run workspace:azupro/raw/azupro/tools/i18n_story_cellmap.py --pairs --out _story_pairs_rowmap.txt
"""
import json
import os
import sys

RUN = r'D:\Mau\WorkSpace\azupro\raw\azupro\run'
TOOLS = r'D:\Mau\WorkSpace\azupro\raw\azupro\tools'
sys.path.insert(0, RUN)
sys.path.insert(0, TOOLS)

import k166_read_table as K  # noqa: E402
from i18n_vstring_unappend import VPool  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

POOL = r'D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res\raw_base_package\sgxxa7se87k97fk2wumbma.r'
TABLE = r'D:\Mau\WorkSpace\azupro\raw\azupro\tables\Tables\story_text.json'
START_KEY = 1536083
START_ROW = 10000101
OUTDIR = TOOLS

# (field_offset, dataset 列名)
CELLS = [(1024, 'Dialog_Detail')] + [(1536 + 512 * i, 'Option%d' % i) for i in range(8)]


def has_kana(s):
    for ch in s:
        o = ord(ch)
        if 0x3040 <= o <= 0x30FF or 0x31F0 <= o <= 0x31FF:
            return True
    return False


def build(limit=0):
    """返回 cells: [(key, row_id, field, col, jp, zh, resolved)]。"""
    dec, entries = K.load()
    t = K.Table(dec, entries['story_text'], 'story_text')
    keys = t.keys()
    names = t.names
    colidx = {n: i for i, n in enumerate(names)}
    pool = VPool(POOL)
    data = json.load(open(TABLE, encoding='utf-8'))
    by_id = {r['id']: r for r in data}
    i0 = keys.index(START_ROW)
    out = []
    idx = 0
    resolved_bad = 0
    resolved_ok = 0
    resolved_empty = 0
    ds_missing = 0
    for r in range(i0, len(keys)):
        rid = keys[r]
        raw = t.raw_row(r)
        row_ds = by_id.get(rid)
        if row_ds is None:
            ds_missing += 1
        for field, col in CELLS:
            vkey = raw[colidx[col]]
            if not vkey:
                continue
            s = pool.read_key(vkey)
            if s is None or not s.strip():
                resolved_empty += 1
                continue
            want = str((rid << 32) | field)
            if s == want:
                resolved_ok += 1
            else:
                resolved_bad += 1
                if resolved_bad <= 8:
                    print('ID_MISMATCH row=%d field=%d got=%r want=%r' % (rid, field, s[:32], want))
            key = START_KEY + idx
            jp = pool.read_key(key)
            zh = (row_ds or {}).get(col, '') or ''
            out.append((key, rid, field, col, jp, zh.strip(), s))
            idx += 1
            if limit and idx >= limit:
                return out, dict(resolved_ok=resolved_ok, resolved_bad=resolved_bad,
                                 resolved_empty=resolved_empty, ds_missing=ds_missing, rows=idx)
    return out, dict(resolved_ok=resolved_ok, resolved_bad=resolved_bad,
                     resolved_empty=resolved_empty, ds_missing=ds_missing, rows=idx)


def main():
    a = sys.argv[1:]
    if not a:
        print(__doc__)
        return 2
    n = 0
    if '--probe' in a:
        n = int(a[a.index('--probe') + 1])
    cells, st = build(n)
    print('cells=%d|%s' % (len(cells), st))
    kana_ok = 0
    kana_jp = 0
    zh_kana = 0
    no_kana_both = 0
    printed = 0
    bad_samples = []
    for key, rid, field, col, jp, zh, s in cells:
        if jp is None:
            continue
        ka = has_kana(jp)
        kb = has_kana(zh) if zh else False
        if ka:
            kana_jp += 1
        if kb:
            zh_kana += 1
        if ka and zh and not kb:
            kana_ok += 1
        elif not ka and not kb:
            no_kana_both += 1
        if zh and printed < 12:
            print('key=%d row=%d %-13s jp=%r zh=%r' % (key, rid, col, jp[:40], zh[:32]))
            printed += 1
        if zh and ka and kb:
            if len(bad_samples) < 6:
                bad_samples.append((key, rid, col, jp[:30], zh[:24]))
    print('jp_kana=%d zh_kana=%d kana_ok=%d (%.1f%%) both_no_kana=%d'
          % (kana_jp, zh_kana, kana_ok, 100.0 * kana_ok / max(1, len(cells)), no_kana_both))
    for b in bad_samples:
        print('  ZH_KANA key=%d row=%d %s jp=%r zh=%r' % b)
    if '--map' in a or '--pairs' in a:
        op = os.path.join(OUTDIR, '_story_cellmap.tsv')
        with open(op, 'w', encoding='utf-8', newline='\n') as f:
            for key, rid, field, col, jp, zh, s in cells:
                f.write('%d\t%d\t%d\t%s\t%s\t%s\n' % (key, rid, field, col,
                                                       (jp or '').replace('\n', '\\n'),
                                                       zh.replace('\n', '\\n')))
        print('map_out=%s' % op)
    if '--pairs' in a:
        name = a[a.index('--out') + 1] if '--out' in a else '_story_pairs_rowmap.txt'
        op = os.path.join(OUTDIR, name)
        n_pairs = 0
        n_skip = 0
        with open(op, 'w', encoding='utf-8', newline='\n') as f:
            for key, rid, field, col, jp, zh, s in cells:
                if not jp or not zh:
                    n_skip += 1
                    continue
                f.write('%s\t%s\n' % (jp.replace('\n', '\\n'), zh.replace('\n', '\\n')))
                n_pairs += 1
        print('pairs_out=%s|pairs=%d|skip_no_zh=%d' % (op, n_pairs, n_skip))
    return 0


if __name__ == '__main__':
    sys.exit(main())
