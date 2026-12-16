"""story_text 行集对账：客户端表行 id ↔ 数据集（3217420）行 id（只读）。

判据：两版行集若相同 → 行 id 可直接做对齐键；若有增删 → 报出差集与首分歧位置。
用法：py-run workspace:azupro/raw/azupro/tools/i18n_story_rowdiff.py
"""
import json
import sys

sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\raw\azupro\run')
import k166_read_table as K  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

TABLE = r'D:\Mau\WorkSpace\azupro\raw\azupro\tables\Tables\story_text.json'


def main():
    dec, entries = K.load()
    t = K.Table(dec, entries['story_text'], 'story_text')
    ck = t.keys()
    ds = json.load(open(TABLE, encoding='utf-8'))
    dk = [r['id'] for r in ds]
    print('client_rows=%d  dataset_rows=%d' % (len(ck), len(dk)))
    print('client sorted=%s  dataset sorted=%s'
          % (ck == sorted(ck), dk == sorted(dk)))
    cs, ds_set = set(ck), set(dk)
    print('client_only=%d  dataset_only=%d  common=%d'
          % (len(cs - ds_set), len(ds_set - cs), len(cs & ds_set)))
    co = sorted(cs - ds_set)[:10]
    do = sorted(ds_set - cs)[:10]
    print('client_only_sample=%s' % co)
    print('dataset_only_sample=%s' % do)
    # 首个分歧位置（按各自顺序比对）
    n = min(len(ck), len(dk))
    first = -1
    for i in range(n):
        if ck[i] != dk[i]:
            first = i
            break
    print('first_order_diff=%d' % first)
    if first >= 0:
        lo = max(0, first - 3)
        for i in range(lo, min(first + 6, n)):
            mark = '   ' if ck[i] == dk[i] else '>> '
            print('%s i=%-6d client=%-12d dataset=%d' % (mark, i, ck[i], dk[i]))
    # 共同前缀重叠比例
    same = sum(1 for a, b in zip(ck[:n], dk[:n]) if a == b)
    print('positional_same=%d/%d (%.1f%%)' % (same, n, 100.0 * same / max(1, n)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
