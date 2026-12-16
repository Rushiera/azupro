"""vstring 池结构图（只读诊断）。

迭代 offset 表 -> 每条字符串；按 file offset 每 1 MB 分桶统计：
  n = 串数 · kana = 含假名的串数 · han = 含汉字的串数 · pure_cn = 无假名有汉字
输出：桶表 + 各段样例句（<=40 B 的短串优先）。

用法：py-run workspace:azupro/raw/azupro/tools/i18n_pool_map.py [--bucket 1048576]
"""
import sys

sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\raw\azupro\tools')
from i18n_vstring_patch import Pool  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

BUCKET = 1 << 20
for a in sys.argv[1:]:
    if a.startswith('--bucket='):
        BUCKET = int(a.split('=', 1)[1])


def has_kana(s):
    for ch in s:
        o = ord(ch)
        if 0x3040 <= o <= 0x30FF or 0x31F0 <= o <= 0x31FF:
            return True
    return False


def has_han(s):
    for ch in s:
        o = ord(ch)
        if 0x3400 <= o <= 0x9FFF or 0xF900 <= o <= 0xFAFF:
            return True
    return False


def main():
    pool = Pool()
    buckets = {}
    samples_cn = {}
    samples_jp = {}
    total = 0
    for off, ln, b in pool.iter_strings():
        total += 1
        k = off // BUCKET
        rec = buckets.get(k)
        if rec is None:
            rec = buckets[k] = [0, 0, 0, 0]
        rec[0] += 1
        try:
            s = b.decode('utf-8')
        except UnicodeDecodeError:
            s = b.decode('utf-8', 'replace')
        kana = has_kana(s)
        han = has_han(s)
        if kana:
            rec[1] += 1
        if han:
            rec[2] += 1
        if han and not kana:
            rec[3] += 1
            if ln <= 40 and len(samples_cn.get(k, [])) < 3:
                samples_cn.setdefault(k, []).append(s)
        if kana and ln <= 30 and len(samples_jp.get(k, [])) < 2:
            samples_jp.setdefault(k, []).append(s)
    print('total_strings=%d buckets=%d' % (total, len(buckets)))
    print('%-10s %7s %7s %7s %7s  %s' % ('MB', 'n', 'kana', 'han', 'pure_cn', 'sample'))
    for k in sorted(buckets):
        n, kana, han, pure = buckets[k]
        if n == 0:
            continue
        s = ''
        if samples_cn.get(k):
            s = 'CN: ' + ' | '.join(samples_cn[k])
        elif samples_jp.get(k):
            s = 'JP: ' + ' | '.join(samples_jp[k])
        print('%-10d %7d %7d %7d %7d  %s' % (k, n, kana, han, pure, s[:160]))
    return 0


if __name__ == '__main__':
    sys.exit(main())
