"""剧情块「带状 DP」跨版本对齐（jp 池 ↔ 中文侧，只读）。

依据：`F/2026-12-10_story-text-alignment-paths/record.md` §3.1（首选路径）。
中文侧二选一（`--zh`）：
  `_story_block_zh.jsonl`  汉化补丁容器同序块（3219598）
  `_story_block_ds.jsonl`  数据集 story_text 非空单元格序列（3217420，行 id 与本客户端同一行集）

算法：dp[i][j] = max(配对分, 跳 jp 行 −0.8, 跳 中文行 −0.8)，带宽 band（|j−i−d0| ≤ band）。
分块（`--chunk N`）：每 N 个 jp 行重开一次 DP，d0 由上一块末尾的实测偏移带入 —— 允许整体漂移超过单块带宽。

评分（§3.1 原文）：
  jp 有假名 / 中文无假名 → +1.2 · 双方无假名 → +0.6 · 双方都有假名 → −1.5 · jp 无 / 中文有 → −0.4
  字节长度比 r=len(jp)/len(zh)：0.4≤r≤5 → +0.4；r<0.15 或 r>9 → −0.8
  token 签名（数字数 / {占位}集 / '<'数 / '%'数 / 换行数）一致 → +0.3，否则 −0.4
  gap（跳行）→ −0.8/行

用法：
  py-run workspace:azupro/raw/azupro/tools/i18n_story_banddp.py --n 5000 --band 40 --stats
  py-run workspace:azupro/raw/azupro/tools/i18n_story_banddp.py --zh _story_block_ds.jsonl --chunk 1000 --band 120 --stats --out _story_pairs_dsdp.txt
  py-run workspace:azupro/raw/azupro/tools/i18n_story_banddp.py --sample-from _story_pairs_dsdp.txt 100 --sample-out _story_review_ds_100.txt
"""
import json
import os
import random
import re
import sys

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

OUTDIR = r'D:\Mau\WorkSpace\azupro\raw\azupro\tools'
GAP = 0.8
NEG = -1e18
FW_DIGITS = '０１２３４５６７８９'
PH_RE = re.compile(r'\{[^}]*\}')


def load_block(name):
    path = os.path.join(OUTDIR, name)
    ks = []
    ts = []
    with open(path, encoding='utf-8') as f:
        for line in f:
            if not line.strip():
                continue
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


def norm_digits(s):
    out = []
    for ch in s:
        i = FW_DIGITS.find(ch)
        out.append(str(i) if i >= 0 else ch)
    return ''.join(out)


def sig_of(s):
    t = norm_digits(s)
    digits = 0
    for c in t:
        if '0' <= c <= '9':
            digits += 1
    return (digits, tuple(sorted(PH_RE.findall(t))), t.count('<'), t.count('%'), t.count('\n'))


def punct_bits(s):
    return (('!' in s) or ('！' in s),
            ('?' in s) or ('？' in s),
            ('…' in s) or ('...' in s),
            ('「' in s) or ('『' in s),
            s.endswith('。') or s.endswith('．') or s.endswith('.'))


def features(ts):
    n = len(ts)
    kana = [False] * n
    blen = [0] * n
    sig = [0] * n
    sigmap = {}
    pb = [None] * n
    ks = [None] * n
    for i, s in enumerate(ts):
        kana[i] = has_kana(s)
        blen[i] = len(s.encode('utf-8'))
        sg = sig_of(s)
        v = sigmap.get(sg)
        if v is None:
            v = len(sigmap)
            sigmap[sg] = v
        sig[i] = v
        pb[i] = punct_bits(s)
        ks[i] = frozenset(ch for ch in s if 0x3400 <= ord(ch) <= 0x9FFF or 0xF900 <= ord(ch) <= 0xFAFF)
    return kana, blen, sig, pb, ks


def score1(ka, la, sa, kb, lb, sb, pa=None, pb_=None, kja=None, kzb=None):
    if ka:
        s = -1.5 if kb else 1.2
    else:
        s = -0.4 if kb else 0.6
    lb = lb if lb > 0 else 1
    r = la / lb
    if 0.4 <= r <= 5.0:
        s += 0.4
    elif r < 0.15 or r > 9.0:
        s -= 0.8
    s += 0.3 if sa == sb else -0.4
    # 标点/句式：只在「有一侧为真」的类别上计分（全无标点的行不加常数）
    if pa is not None and pb_ is not None:
        for x, y in zip(pa, pb_):
            if x and y:
                s += 0.30
            elif x or y:
                s -= 0.35
    if kja is not None and kzb is not None and len(kja) >= 2:
        ov = len(kja & kzb) / float(len(kja))
        if ov >= 0.35:
            s += 1.0
        elif ov >= 0.20:
            s += 0.5
        elif ov >= 0.10:
            s += 0.15
        elif ov >= 0.03:
            s -= 0.10
        else:
            s -= 0.6
    return s


GAP_OPEN = 1.2
GAP_EXT = 0.12


def run_dp(jt, zt, feats_j, feats_z, i0, i1, band, d0):
    """带状 DP（仿射空位：开 1.2 / 续 0.12）+ 标点句式项。

    版本差异通常是**成块增删**，散点空位不该与整段空位同罚 —— 单条 gap 0.8 的线性罚会让
    「随机挑一处插 gap」与「在真变点插 gap」代价相同，这正是旧版 ±1 错位的来源。
    """
    jkana, jblen, jsig, jpb = feats_j[0], feats_j[1], feats_j[2], feats_j[3]
    zkana, zblen, zsig, zpb = feats_z[0], feats_z[1], feats_z[2], feats_z[3]
    jks = feats_j[4]
    zks = feats_z[4]
    Mlen = len(zt)
    Ms, As, Bs = [], [], []
    los = []
    for i in range(i0, i1):
        c = i + d0
        lo = max(0, c - band)
        hi = min(Mlen - 1, c + band)
        if hi < lo:
            raise SystemExit('band 覆盖不到 (i=%d lo=%d hi=%d d0=%d)' % (i, lo, hi, d0))
        w = hi - lo + 1
        mc = [NEG] * w
        ac = [NEG] * w
        bc = [NEG] * w
        ka, la, sa, pa = jkana[i], jblen[i], jsig[i], jpb[i]
        if i == i0:
            for k in range(w):
                mc[k] = 0.0
                ac[k] = 0.0
                bc[k] = 0.0
        else:
            mp, ap, bp = Ms[-1], As[-1], Bs[-1]
            plo = los[-1]
            pl = len(mp)
            for k in range(w):
                j = lo + k
                sc = score1(ka, la, sa, zkana[j], zblen[j], zsig[j], pa, zpb[j], jks[i], zks[j])
                best = NEG
                if plo <= j - 1 < plo + pl:
                    t = j - 1 - plo
                    v = mp[t]
                    if ap[t] > v:
                        v = ap[t]
                    if bp[t] > v:
                        v = bp[t]
                    best = v + sc
                mc[k] = best
                best = NEG
                if plo <= j < plo + pl:
                    t = j - plo
                    v = mp[t] - GAP_OPEN
                    if ap[t] - GAP_EXT > v:
                        v = ap[t] - GAP_EXT
                    if bp[t] - GAP_OPEN > v:
                        v = bp[t] - GAP_OPEN
                    best = v
                ac[k] = best
                best = NEG
                if k > 0:
                    v = mc[k - 1] - GAP_OPEN
                    if bc[k - 1] - GAP_EXT > v:
                        v = bc[k - 1] - GAP_EXT
                    if ac[k - 1] - GAP_OPEN > v:
                        v = ac[k - 1] - GAP_OPEN
                    best = v
                bc[k] = best
        Ms.append(mc)
        As.append(ac)
        Bs.append(bc)
        los.append(lo)

    def gv(arrs, i, j):
        if i < i0 or i >= i1:
            return NEG
        lo = los[i - i0]
        arr = arrs[i - i0]
        if lo <= j < lo + len(arr):
            return arr[j - lo]
        return NEG

    jstar = los[-1]
    best_val = NEG
    row_last = los[-1]
    wlast = len(Ms[-1])
    for k in range(wlast):
        j = row_last + k
        for arr in (Ms[-1], As[-1], Bs[-1]):
            if arr[k] > best_val:
                best_val = arr[k]
                jstar = j

    i, j = i1 - 1, jstar
    state = 0
    vbest = NEG
    for st, arrs in enumerate((Ms, As, Bs)):
        v = gv(arrs, i, j)
        if v > vbest:
            vbest = v
            state = st
    pairs = []
    gap_a = 0
    gap_b = 0
    while i >= i0 and j >= 0:
        if state == 0:
            pairs.append((i, j))
            vm = gv(Ms, i - 1, j - 1)
            va = gv(As, i - 1, j - 1)
            vb = gv(Bs, i - 1, j - 1)
            if vm >= va and vm >= vb:
                state = 0
            elif va >= vb:
                state = 1
            else:
                state = 2
            i -= 1
            j -= 1
        elif state == 1:
            gap_a += 1
            c1 = gv(Ms, i - 1, j) - GAP_OPEN
            c2 = gv(As, i - 1, j) - GAP_EXT
            c3 = gv(Bs, i - 1, j) - GAP_OPEN
            if c1 >= c2 and c1 >= c3:
                state = 0
            elif c2 >= c3:
                state = 1
            else:
                state = 2
            i -= 1
        else:
            gap_b += 1
            c1 = gv(Ms, i, j - 1) - GAP_OPEN
            c2 = gv(Bs, i, j - 1) - GAP_EXT
            c3 = gv(As, i, j - 1) - GAP_OPEN
            if c1 >= c2 and c1 >= c3:
                state = 0
            elif c2 >= c3:
                state = 2
            else:
                state = 1
            j -= 1
    pairs.reverse()
    return pairs, gap_a, gap_b, jstar


def stats(pairs, gap_a, gap_b, jt, zt, feats_j, feats_z, jstar, M):
    jkana, jblen, jsig = feats_j[0], feats_j[1], feats_j[2]
    zkana, zblen, zsig = feats_z[0], feats_z[1], feats_z[2]
    print('pairs=%d gap_jp=%d gap_zh=%d jstar=%d (zh rows=%d)'
          % (len(pairs), gap_a, gap_b, jstar, M))
    if not pairs:
        return
    deltas = [j - i for i, j in pairs]
    print('delta(min/max)=%d/%d first=%d last=%d' % (min(deltas), max(deltas), deltas[0], deltas[-1]))
    jumps = [b - a for a, b in zip(deltas, deltas[1:])]
    print('delta_non_monotonic=%d max_step=%+d min_step=%+d'
          % (sum(1 for d in jumps if d < 0), max(jumps) if jumps else 0, min(jumps) if jumps else 0))
    big = [(k, pairs[k][0], pairs[k][1], d) for k, d in enumerate(jumps) if abs(d) >= 4]
    print('big_steps(|d|>=4)=%d' % len(big))
    for b in big[:10]:
        k, i, j, d = b
        print('  step %+d @ pair#%d i=%d(%r) j=%d(%r)' % (d, k, i, (jt[i] or '')[:14], j, (zt[j] or '')[:10]))
    kana_ok = sum(1 for i, j in pairs if jkana[i] and not zkana[j])
    print('kana_ok=%d (%.1f%%) jp_no_kana=%d zh_kana=%d'
          % (kana_ok, 100.0 * kana_ok / max(1, len(pairs)),
             sum(1 for i, _ in pairs if not jkana[i]), sum(1 for _, j in pairs if zkana[j])))
    print('  head: i=%d jp=%r | zh=%r' % (pairs[0][0], jt[pairs[0][0]][:34], zt[pairs[0][1]][:24]))
    print('  tail: i=%d jp=%r | zh=%r' % (pairs[-1][0], jt[pairs[-1][0]][:34], zt[pairs[-1][1]][:24]))


def write_pairs(pairs, jt, zt, name):
    path = os.path.join(OUTDIR, name)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        for i, j in pairs:
            f.write('%s\t%s\n' % (jt[i].replace('\n', '\\n'), zt[j].replace('\n', '\\n')))
    print('out=%s|lines=%d' % (path, len(pairs)))
    return path


def do_sample(name, nsample, seg_count=10, seed=20261210):
    path = os.path.join(OUTDIR, name)
    rows = []
    with open(path, encoding='utf-8') as f:
        for line in f:
            if line.strip():
                rows.append(line.rstrip('\n'))
    rnd = random.Random(seed)
    per = max(1, nsample // seg_count)
    picks = []
    for s in range(seg_count):
        lo = s * len(rows) // seg_count
        hi = (s + 1) * len(rows) // seg_count
        if hi <= lo:
            continue
        idx = rnd.sample(range(lo, hi), min(per, hi - lo))
        picks.extend(sorted(idx))
    return rows, picks


def main():
    a = sys.argv[1:]
    if not a:
        print(__doc__)
        return 2
    if a[0] == '--sample-range':
        # --sample-range <idx文件> <i0> <i1> <n> <out>
        name = a[1]
        i0 = int(a[2])
        i1 = int(a[3])
        ns = int(a[4])
        out = a[5]
        ip = os.path.join(OUTDIR, name)
        jp = load_block('_story_block_jp.jsonl')[1]
        zt = load_block('_story_block_zh.jsonl')[1]
        cand = []
        with open(ip, encoding='utf-8') as f:
            for line in f:
                if not line.strip():
                    continue
                x, y = line.split('\t')
                x = int(x)
                if i0 <= x < i1:
                    cand.append((x, int(y)))
        rnd = random.Random(20261210)
        pick = rnd.sample(cand, min(ns, len(cand)))
        pick.sort()
        op = os.path.join(OUTDIR, out)
        with open(op, 'w', encoding='utf-8', newline='\n') as f:
            for x, y in pick:
                f.write('%d\t%s\t%s\n' % (x, jp[x].replace('\n', '\\n'), zt[y].replace('\n', '\\n')))
        print('sample_range|i=%d..%d|cand=%d|picked=%d|out=%s' % (i0, i1, len(cand), len(pick), op))
        return 0
    if a[0] == '--sample-from':
        name = a[1]
        nsample = int(a[2]) if len(a) > 2 else 100
        out = a[a.index('--sample-out') + 1] if '--sample-out' in a else '_story_review.txt'
        rows, picks = do_sample(name, nsample)
        op = os.path.join(OUTDIR, out)
        with open(op, 'w', encoding='utf-8', newline='\n') as f:
            for idx in picks:
                f.write('%d\t%s\n' % (idx, rows[idx]))
        print('sample|src=%s|rows=%d|picked=%d|out=%s' % (name, len(rows), len(picks), op))
        return 0
    band = 40
    n = 5000
    i0 = 0
    out = ''
    zhfile = '_story_block_zh.jsonl'
    chunk = 0
    want_stats = '--stats' in a
    if '--band' in a:
        band = int(a[a.index('--band') + 1])
    if '--n' in a:
        n = int(a[a.index('--n') + 1])
    if '--i0' in a:
        i0 = int(a[a.index('--i0') + 1])
    if '--out' in a:
        out = a[a.index('--out') + 1]
    if '--zh' in a:
        zhfile = a[a.index('--zh') + 1]
    if '--chunk' in a:
        chunk = int(a[a.index('--chunk') + 1])
    jk, jt = load_block('_story_block_jp.jsonl')
    zk, zt = load_block(zhfile)
    print('jp_block|n=%d|%d..%d' % (len(jt), jk[0], jk[-1]))
    print('zh_block|file=%s|n=%d' % (zhfile, len(zt)))
    fj = features(jt)
    fz = features(zt)
    all_pairs = []
    tot_ga = tot_gb = 0
    if chunk > 0:
        d0 = 0
        pos = 0
        nchunk = 0
        while pos < len(jt):
            i1 = min(len(jt), pos + chunk)
            pairs, ga, gb, jstar = run_dp(jt, zt, fj, fz, pos, i1, band, d0)
            all_pairs.extend(pairs)
            tot_ga += ga
            tot_gb += gb
            nchunk += 1
            if pairs:
                d0 = pairs[-1][1] - pairs[-1][0]
            else:
                d0 = pos + d0 - pos
            print('chunk#%d|i=%d..%d|pairs=%d|end_drift=%+d' % (nchunk, pos, i1 - 1, len(pairs), d0))
            pos = i1
        print('chunks=%d' % nchunk)
        pairs_all = all_pairs
        if want_stats:
            stats(pairs_all, tot_ga, tot_gb, jt, zt, fj, fz, all_pairs[-1][1] if all_pairs else 0, len(zt))
    else:
        i1 = len(jt) if n <= 0 else min(len(jt), i0 + n)
        pairs_all, ga, gb, jstar = run_dp(jt, zt, fj, fz, i0, i1, band, 0)
        print('dp|band=%d|i=%d..%d|M=%d' % (band, i0, i1 - 1, len(zt)))
        if want_stats:
            stats(pairs_all, ga, gb, jt, zt, fj, fz, jstar, len(zt))
    if out:
        write_pairs(pairs_all, jt, zt, out)
        if '--idx-out' in a:
            ip = os.path.join(OUTDIR, a[a.index('--idx-out') + 1])
            with open(ip, 'w', encoding='utf-8', newline='\n') as f:
                for i, j in pairs_all:
                    f.write('%d\t%d\n' % (i, j))
            print('idx_out=%s|lines=%d' % (ip, len(pairs_all)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
