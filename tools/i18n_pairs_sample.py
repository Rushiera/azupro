# -*- coding: utf-8 -*-
"""二轮抽检抽样器 — 从 _pairs_clean.txt 分层随机抽 N 对（排除已回滚 id）。

用法：
  py-run workspace:azupro/raw/azupro/tools/i18n_pairs_sample.py --pairs <_pairs_clean.txt> \
      --exclude <_pairs_rollback_ids.txt> --out <_pairs_sample100.txt> [--n 100] [--segments 10]

判据：
  - 输出行号 = _pairs_clean.txt 的 1-based 行号（复核时按行号回指）
  - 分层：按行序切 segments 段，每段抽 n/segments 条（固定 seed，可复跑）
"""
import argparse
import random
import re


def load_excluded(path):
    """读错配 id 清单：行首整数是 review 面 idx（0-based，= _pairs_clean 行号 - 1）。

    🔴 坑：`_pairs_rollback_ids.txt` 首列沿用 `_audit_review_all.txt` 的 idx（0-based），
    而 `_pairs_clean.txt` 按行号（1-based）读 —— 两者差 1。按行号直接减会把整段样本偏一位
    （判例：2026-12-10 二轮抽检首次采样抽进 6 条已回滚对）。
    """
    out = set()
    with open(path, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            m = re.match(r'(\d+)', line)
            if m:
                out.add(int(m.group(1)))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pairs', required=True)
    ap.add_argument('--exclude', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--n', type=int, default=100)
    ap.add_argument('--segments', type=int, default=10)
    ap.add_argument('--seed', type=int, default=20261210)
    a = ap.parse_args()

    with open(a.pairs, encoding='utf-8') as f:
        rows = f.read().splitlines()
    excl = load_excluded(a.exclude)
    pool = [(i + 1, r) for i, r in enumerate(rows) if r.strip() and i not in excl]

    rnd = random.Random(a.seed)
    per = max(1, a.n // a.segments)
    picks = []
    for s in range(a.segments):
        lo = s * len(pool) // a.segments
        hi = (s + 1) * len(pool) // a.segments
        chunk = pool[lo:hi]
        k = min(per, len(chunk))
        picks.extend(sorted(rnd.sample(chunk, k)))
    picks = picks[:a.n]

    with open(a.out, 'w', encoding='utf-8') as f:
        f.write('# 二轮抽检样本 | pool=%d excluded=%d picked=%d seed=%d segments=%d\n'
                % (len(pool), len(excl), len(picks), a.seed, a.segments))
        for idx, row in picks:
            cols = row.split('\t')
            jp = cols[0] if cols else ''
            zh = cols[1] if len(cols) > 1 else ''
            f.write('%d\t%s\t%s\n' % (idx, jp, zh))

    print('pool=%d excluded=%d picked=%d out=%s' % (len(pool), len(excl), len(picks), a.out))


if __name__ == '__main__':
    main()
