"""判别力体检：对「jp 行 ↔ 中文行」的候选偏移，比较各类信号的一致率（只读）。

用途：判断标点 / 句式类信号能否把「真配对的偏移」与「±1 邻居」分开，从而给带状 DP 加分项。
用法：py-run workspace:azupro/raw/azupro/tools/i18n_story_discrim.py [--zh _story_block_zh.jsonl] [--n 3000]
"""
import json
import os
import random
import sys

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

OUTDIR = r'D:\Mau\WorkSpace\azupro\raw\azupro\tools'


def load(name):
    ks, ts = [], []
    with open(os.path.join(OUTDIR, name), encoding='utf-8') as f:
        for line in f:
            r = json.loads(line)
            ks.append(r['key'])
            ts.append(r['t'] or '')
    return ks, ts


def has_kana(s):
    for ch in s:
        o = ord(ch)
        if 0x3040 <= o <= 0x30FF or 0x31F0 <= o <= 0x31FF:
            return True
    return False


def psig(s):
    return (('!' in s) or ('！' in s),
            ('?' in s) or ('？' in s),
            ('…' in s) or ('...' in s),
            ('~' in s) or ('〜' in s) or ('～' in s),
            ('「' in s) or ('『' in s),
            ('♪' in s),
            s.endswith('。') or s.endswith('．') or s.endswith('.'))


def main():
    a = sys.argv[1:]
    zhname = a[a.index('--zh') + 1] if '--zh' in a else '_story_block_zh.jsonl'
    n = int(a[a.index('--n') + 1]) if '--n' in a else 3000
    jk, jt = load('_story_block_jp.jsonl')
    zk, zt = load(zhname)
    base = []
    if '--pairs-idx' in a:
        ip = a[a.index('--pairs-idx') + 1]
        with open(os.path.join(OUTDIR, ip), encoding='utf-8') as f:
            for line in f:
                if line.strip():
                    i, j = line.split('\t')
                    base.append((int(i), int(j)))
        rnd = random.Random(20261210)
        base = rnd.sample(base, min(n, len(base)))
        print('sample_from_pairs=%d' % len(base))
        for off in (0, 1, -1, 2, -2):
            same = 0
            tot = 0
            for i, j in base:
                jj = j + off
                if jj < 0 or jj >= len(zt):
                    continue
                tot += 1
                if psig(jt[i]) == psig(zt[jj]):
                    same += 1
            print('offset=%+d punct_match=%.3f (n=%d)' % (off, same / max(1, tot), tot))
        cats = ['!', '?', '…', '~', '「', '♪', '。结尾']
        for c in range(len(cats)):
            row = []
            for off in (0, 1, -1):
                same = 0
                tot = 0
                for i, j in base:
                    jj = j + off
                    if jj < 0 or jj >= len(zt):
                        continue
                    tot += 1
                    if psig(jt[i])[c] == psig(zt[jj])[c]:
                        same += 1
                row.append('off%+d=%.3f' % (off, same / max(1, tot)))
            print('  cat=%-6s %s' % (cats[c], ' '.join(row)))
        # 汉字重叠（仅对 jp 无假名的标签行）
        def kj(s):
            return set(ch for ch in s if 0x3400 <= ord(ch) <= 0x9FFF or 0xF900 <= ord(ch) <= 0xFAFF)
        for tag, lo, hi in (('dlg(i<18000)', 0, 18000), ('tail(i>=18000)', 18000, 99999)):
            print('overlap %s:' % tag)
            for off in (0, 1, -1):
                vals = []
                for i, j in base:
                    if not (lo <= i < hi):
                        continue
                    jj = j + off
                    if jj < 0 or jj >= len(zt):
                        continue
                    a = kj(jt[i])
                    if not a:
                        continue
                    b = kj(zt[jj])
                    vals.append(len(a & b) / float(len(a)))
                print('  off%+d mean=%.3f n=%d' % (off, sum(vals) / max(1, len(vals)), len(vals)))
        return 0
    rnd = random.Random(20261210)
    idxs = rnd.sample([i for i in range(len(jt)) if has_kana(jt[i])], min(n, len(jt)))
    print('sample=%d zh=%s' % (len(idxs), zhname))
    for off in (0, 1, -1, 2, -2):
        same = 0
        tot = 0
        for i in idxs:
            j = i + off
            if j < 0 or j >= len(zt):
                continue
            tot += 1
            if psig(jt[i]) == psig(zt[j]):
                same += 1
        print('offset=%+d punct_match=%.3f (n=%d)' % (off, same / max(1, tot), tot))
    # 单类信号明细（offset 0 vs +1）
    cats = ['!', '?', '…', '~', '「', '♪', '。结尾']
    for c in range(len(cats)):
        for off in (0, 1, -1):
            same = 0
            tot = 0
            for i in idxs:
                j = i + off
                if j < 0 or j >= len(zt):
                    continue
                tot += 1
                if psig(jt[i])[c] == psig(zt[j])[c]:
                    same += 1
            print('  cat=%-6s offset=%+d match=%.3f' % (cats[c], off, same / max(1, tot)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
