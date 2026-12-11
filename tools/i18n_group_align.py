"""组锚批量配对（H §22.3 路 A）· 只读。

子命令：
  stat  <池> <tables目录> <表名[,表名2]> [out.tsv]   两侧聚组统计（只报 n>=3 与 n==5）
  align <池> <tables目录> <表名> [out.tsv]             5 档组序列按序对齐，输出对照表供人评
  plan  <池> <tables目录> <表名> [out.pairs] [--dry]  对齐 → `日文<TAB>中文` pairs

基名归一化：去掉结尾「（中文）」括号段（我们追加/flip 过的条目），再去空白。
判据（§22.3）：① 组内前缀 ⊆ 五档 且 n>=3  ② 两侧组内条数相等  ③ 前缀映射 5/5
"""
import json
import os
import re
import sys

sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\tools')
from i18n_vstring_unappend import VPool  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

JP = ['普通', '上質', '極上', '逸品', '至高']
CN = ['普通', '优质', '卓越', '完美', '臻品']
JP_RE = re.compile(r'^(普通|上質|極上|逸品|至高)[のな]?(.+)$')
CN_RE = re.compile(r'^(普通|优质|卓越|完美|臻品)(.+)$')
MAP = {'普通': '普通', '上質': '优质', '極上': '卓越', '逸品': '完美', '至高': '臻品'}
OUTDIR = r'D:\Mau\WorkSpace\azupro\tools'


def norm_base(b):
    b = b.strip()
    for ch in ('（', '('):
        i = b.find(ch)
        if i > 0:
            b = b[:i]
    return b.strip()


def is_name(b):
    """名字 vs 描述：描述带句读且长（池里 desc 也带「普通の…」前缀，必须排除）"""
    if not b or len(b) > 24:
        return False
    for ch in ('。', '、', '\n', '…'):
        if ch in b:
            return False
    return True


def pool_groups(pool):
    p = VPool(pool)
    groups = {}
    for key, off, s in p.iter_strings():
        m = JP_RE.match(s)
        if not m:
            continue
        pre, base = m.group(1), norm_base(m.group(2))
        if not is_name(base):
            continue
        groups.setdefault(base, []).append((key, pre, s))
    return groups


def ds_groups(tables_root, table):
    path = os.path.join(tables_root, 'Tables', table + '.json')
    with open(path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    groups = {}
    for r in data:
        if not isinstance(r, dict):
            continue
        nm = r.get('name')
        if not isinstance(nm, str):
            continue
        m = CN_RE.match(nm)
        if not m:
            continue
        pre, base = m.group(1), norm_base(m.group(2))
        if not base:
            continue
        groups.setdefault(base, []).append((r.get('id'), pre, nm))
    return groups


def five(groups, is_pool):
    """只保留「前缀集合 == 五档全集」且 n==5 的组，按最小 key/id 排序"""
    out = []
    for base, v in groups.items():
        pres = {p for _, p, _ in v}
        if len(v) != 5 or pres != set(JP if is_pool else CN):
            continue
        lo = min(k for k, _, _ in v if k is not None)
        out.append((lo, base, v))
    out.sort(key=lambda x: x[0])
    return out


def stat(pool, tables_root, table, out):
    pg = pool_groups(pool)
    pf = five(pg, True)
    print('pool_groups=%d five=%d' % (len(pg), len(pf)))
    lines = ['POOL\t%d\t%s' % (lo, base) for lo, base, _ in pf]
    for t in table.split(','):
        dg = ds_groups(tables_root, t)
        df = five(dg, False)
        print('[%s] ds_groups=%d five=%d' % (t, len(dg), len(df)))
        lines += ['DS\t%s\t%d\t%s' % (t, lo, base) for lo, base, _ in df]
    tgt = out or os.path.join(OUTDIR, '_grp_stat.tsv')
    with open(tgt, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    print('out=%s lines=%d' % (tgt, len(lines)))
    return 0


def _kanji(s):
    return {c for c in s if '\u4e00' <= c <= '\u9fff'}


def _overlap(a, b):
    ka, kb = _kanji(a), _kanji(b)
    if not ka or not kb:
        return 0.0
    return len(ka & kb) / float(max(1, min(len(ka), len(kb))))


def dp_align(pf, df):
    """NW：match = 汉字重叠(0..1) / gap = -0.5。返回 [(i or None, j or None)]"""
    n, m = len(pf), len(df)
    gap = -0.5
    dp = [[0.0] * (m + 1) for _ in range(n + 1)]
    bt = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        dp[i][0] = gap * i
        bt[i][0] = 1
    for j in range(1, m + 1):
        dp[0][j] = gap * j
        bt[0][j] = 2
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            best = dp[i - 1][j - 1] + _overlap(pf[i - 1][1], df[j - 1][1])
            b = 0
            if dp[i - 1][j] + gap > best:
                best, b = dp[i - 1][j] + gap, 1
            if dp[i][j - 1] + gap > best:
                best, b = dp[i][j - 1] + gap, 2
            dp[i][j], bt[i][j] = best, b
    out = []
    i, j = n, m
    while i > 0 or j > 0:
        b = bt[i][j]
        if i > 0 and j > 0 and b == 0:
            out.append((i - 1, j - 1))
            i -= 1
            j -= 1
        elif i > 0 and (j == 0 or b == 1):
            out.append((i - 1, None))
            i -= 1
        else:
            out.append((None, j - 1))
            j -= 1
    out.reverse()
    return out


def align(pool, tables_root, table, out):
    pg = pool_groups(pool)
    dg = ds_groups(tables_root, table)
    pf = five(pg, True)
    df = five(dg, False)
    print('pool5=%d ds5=%d' % (len(pf), len(df)))
    pairs = dp_align(pf, df)
    lines = []
    for idx, (i, j) in enumerate(pairs):
        pb = pf[i][1] if i is not None else '-'
        db = df[j][1] if j is not None else '-'
        plo = pf[i][0] if i is not None else -1
        dlo = df[j][0] if j is not None else -1
        flag = 'PAIR' if (i is not None and j is not None) else ('POOL_ONLY' if i is not None else 'DS_ONLY')
        lines.append('ALIGN\t%d\t%s\t%d\t%d\t%.2f\t%s\t%s' % (idx, flag, plo, dlo, _overlap(pb, db), pb, db))
    tgt = out or os.path.join(OUTDIR, '_grp_align_%s.tsv' % table)
    with open(tgt, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    print('out=%s lines=%d pair=%d gap=%d'
          % (tgt, len(lines), sum(1 for x in lines if '\tPAIR\t' in x), sum(1 for x in lines if 'ONLY' in x)))
    for ln in lines:
        print(ln)
    return 0


def plan(pool, tables_root, table, out, dry, drop_ds, drop_pool):
    pg = pool_groups(pool)
    dg = ds_groups(tables_root, table)
    pf = five(pg, True)
    df = five(dg, False)
    if drop_ds:
        ids = set(str(x) for x in drop_ds)
        df = [g for g in df if str(g[0]) not in ids]
    if drop_pool:
        bases = set(drop_pool)
        pf = [g for g in pf if g[1] not in bases]
    print('pool5=%d ds5=%d' % (len(pf), len(df)))
    pairs = []
    for i, j in dp_align(pf, df):
        if i is None or j is None:
            continue
        pv = pf[i][2]
        dv = df[j][2]
        jmap = {p: s for _, p, s in pv}
        cmap = {p: s for _, p, s in dv}
        for p in JP:
            cs = cmap.get(MAP[p])
            if cs is None:
                continue
            pairs.append('%s\t%s' % (jmap[p], cs))
    print('pairs=%d' % len(pairs))
    if not dry:
        tgt = out or os.path.join(OUTDIR, '_grp_pairs_%s.txt' % table)
        with open(tgt, 'w', encoding='utf-8', newline='\n') as f:
            f.write('\n'.join(pairs) + '\n')
        print('out=%s' % tgt)
    return 0


def scan(pool, tables_root, out):
    """遍历数据集全部表，找出可被五档组锚对齐的表（name 列带中文品质前缀，5 条一组 >=3 组）"""
    pg = pool_groups(pool)
    pf = five(pg, True)
    print('pool five-groups=%d' % len(pf))
    tdir = os.path.join(tables_root, 'Tables')
    names = sorted(x for x in os.listdir(tdir) if x.endswith('.json'))
    lines = []
    for fn in names:
        t = fn[:-5]
        try:
            dg = ds_groups(tables_root, t)
        except Exception as e:  # noqa: BLE001
            continue
        df = five(dg, False)
        if len(df) >= 3:
            lines.append('TABLE\t%s\t%d\t%s' % (t, len(df), ','.join(b for _, b, _ in df[:3])))
    print('tables=%d hit=%d' % (len(names), len(lines)))
    tgt = out or os.path.join(OUTDIR, '_grp_scan_tables.tsv')
    with open(tgt, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    print('out=%s' % tgt)
    for ln in lines[:40]:
        print(ln)
    return 0


def main():
    a = sys.argv[1:]
    if not a:
        print(__doc__)
        return 2
    cmd = a[0]
    drop_ds, drop_pool, pos = [], [], []
    i = 0
    args = a[1:]
    while i < len(args):
        x = args[i]
        if x == '--drop-ds':
            i += 1
            drop_ds += args[i].split(',')
        elif x == '--drop-pool':
            i += 1
            drop_pool += args[i].split(',')
        elif x != '--dry':
            pos.append(x)
        i += 1
    if cmd == 'stat':
        return stat(pos[0], pos[1], pos[2], pos[3] if len(pos) > 3 else None)
    if cmd == 'align':
        return align(pos[0], pos[1], pos[2], pos[3] if len(pos) > 3 else None)
    if cmd == 'scan':
        return scan(pos[0], pos[1], pos[2] if len(pos) > 2 else None)
    if cmd == 'plan':
        return plan(pos[0], pos[1], pos[2], pos[3] if len(pos) > 3 else None, '--dry' in a, drop_ds, drop_pool)
    print('unknown cmd=%s' % cmd)
    return 2


if __name__ == '__main__':
    sys.exit(main())
