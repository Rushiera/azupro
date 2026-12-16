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

sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\raw\azupro\tools')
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
OUTDIR = r'D:\Mau\WorkSpace\azupro\raw\azupro\tools'


SNAPDIR = r'D:\Mau\WorkSpace\azupro\raw\azupro\vendor-backup\vstring_pool'
_BAKP = None


def bak_pool():
    """追加判定用的基线池（备份快照）。加载一次，失败则 False 记忆。"""
    global _BAKP
    if _BAKP is False:
        return None
    if _BAKP is None:
        try:
            files = sorted(g for g in os.listdir(SNAPDIR) if g.startswith('cur_') and g.endswith('.r'))
            _BAKP = VPool(os.path.join(SNAPDIR, files[-1])) if files else False
            if _BAKP:
                print('bak=%s' % files[-1])
        except Exception:  # noqa: BLE001
            _BAKP = False
    return _BAKP or None


def norm_base(b, key=None):
    """去掉「我们追加 / flip 过的括号尾段」；原文括号（`ポポクッキー（小）`）整串保留。

    🔴 判据（2026-12-13 · 备份锚定，不按括号形态猜）：同 key 的备份串 == 现役串
    ⇒ 括号是原文 → 保留；不等或备份无此 key ⇒ 我们追加过（`中文（日文）`）→ 截到括号前。
    这是 `9002901 小份波波饼` 被误判「池侧缺」的真因：`（小）` 被无条件截断，
    与无规格同名族合并成 10 条 ⇒ five() 判废。
    """
    b = b.strip()
    if key is None:
        return b
    for ch in ('（', '('):
        i = b.find(ch)
        if i > 0:
            bp = bak_pool()
            orig = bp.read_key(key) if bp is not None else None
            # 注意：这里的 b 只是「品质前缀之后的部分」，orig 是整串 ⇒ 用后缀比较
            if orig is not None and orig.strip().endswith(b):
                return b
            return b[:i].strip()
    return b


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
        pre, base = m.group(1), norm_base(m.group(2), key)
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


def pair_group(pv, dv):
    """组对组 → 5 条名字 pairs"""
    out = []
    jmap = {p: s for _, p, s in pv}
    cmap = {p: s for _, p, s in dv}
    for p in JP:
        cs = cmap.get(MAP[p])
        if cs is None:
            continue
        out.append('%s\t%s' % (jmap[p], cs))
    return out


def desc_after(p, k, limit):
    """档位 k 之后的第一条「描述」串（跳过效果串与纯名字串）。"""
    for kk in range(k + 1, limit):
        s = p.read_key(kk)
        if not s:
            continue
        if '効果時間' in s:
            continue
        m = JP_RE.match(s) or CN_RE.match(s)
        body = norm_base(m.group(2)) if m else s
        if len(body) < 20 and '。' not in body and '\n' not in body:
            continue
        return s
    return None


def digits(s):
    return sorted(re.findall(r'\d+', s))


REV = {v: k for k, v in MAP.items()}


def plan(pool, tables_root, table, out, dry, drop_ds, drop_pool, binds=None, with_desc=False):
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
    fixed = []
    for spec in (binds or []):
        try:
            a, b = spec.split('=')
            a, b = int(a), int(b)
        except ValueError:
            print('BIND_BAD %s' % spec)
            continue
        pi = next((i for i, g in enumerate(pf) if g[0] == a), None)
        di = next((i for i, g in enumerate(df) if g[0] == b), None)
        if pi is None or di is None:
            print('BIND_MISS %s (pool_found=%s ds_found=%s)' % (spec, pi is not None, di is not None))
            continue
        fixed.append((pf[pi], df[di]))
        pf = pf[:pi] + pf[pi + 1:]
        df = df[:di] + df[di + 1:]
    print('pool5=%d ds5=%d fixed=%d' % (len(pf), len(df), len(fixed)))
    pairs = []
    matched = []
    for pv, dv in fixed:
        matched.append((pv, dv))
        pairs += pair_group(pv[2], dv[2])
    for i, j in dp_align(pf, df):
        if i is None or j is None:
            continue
        matched.append((pf[i], df[j]))
        pairs += pair_group(pf[i][2], df[j][2])
    print('pairs=%d groups=%d' % (len(pairs), len(matched)))
    if with_desc:
        with open(os.path.join(tables_root, 'Tables', table + '.json'), 'r', encoding='utf-8') as f:
            rows = {r.get('id'): r for r in json.load(f) if isinstance(r, dict)}
        p = VPool(pool)
        dl, unresolved = [], []
        for pg_i, dg_i in matched:
            items = sorted(pg_i[2])
            crow = {REV.get(cpre, cpre): rows.get(i, {}) for i, cpre, _ in dg_i[2]}
            cands = []
            for idx, (k, pre, name) in enumerate(items):
                nxt = items[idx + 1][0] if idx + 1 < len(items) else k + 6
                eff, short, lng = None, None, None
                for kk in range(k + 1, min(nxt, k + 6)):
                    s = p.read_key(kk)
                    if not s or s == name:
                        continue
                    m = JP_RE.match(s) or CN_RE.match(s)
                    body = norm_base(m.group(2)) if m else s
                    if m and len(body) < 25 and '。' not in body and '\n' not in body:
                        continue            # 纯名字（品质前缀 + 短基名，无句读）
                    if '効果時間' in s:
                        if eff is None:
                            eff = s
                        continue
                    if len(body) >= 25 or '\n' in body:
                        # 归属锚：长描述须以本档品质词开头（种子/作物），普通档豁免（食品长描述不带前缀）
                        if lng is None and (pre == '普通' or s.startswith(pre + 'の') or s.startswith(pre + 'な')):
                            lng = s
                    elif len(body) >= 12 or '。' in body or '\n' in body:
                        # 短句归属锚：普通档豁免；其它档须含本组基名（挡相邻异化族/他物品串）
                        if short is None and (pre == '普通' or (pg_i[1] and pg_i[1] in s)):
                            short = s
                cands.append((pre, eff, short, lng))
            # 组级回落：作物族只在「普通」档后放描述，其余档名字连续 ⇒ 用普通档作基准
            pick = lambda i: next((c[i] for c in cands if c[0] == '普通' and c[i]), None)  # noqa: E731
            base_eff, base_short, base_long = pick(1), pick(2), pick(3)

            def ok(a, b):
                da, db = digits(a), digits(b)
                if da and db and da != db:
                    return False
                return 0.30 <= len(a) / float(max(1, len(b))) <= 4.5

            def first_ok(srcs, dst):
                for a in srcs:
                    if a and ok(a, dst):
                        return a
                return None

            for pre, eff, short, lng in cands:
                r = crow.get(pre, {})
                srcs_eff = [x for x in (eff, base_eff) if x]
                srcs_short = [x for x in (short, base_short) if x]
                srcs_long = [x for x in (lng, base_long) if x]
                added = 0
                cdesc = str(r.get('desc') or '').strip()
                if cdesc and '|' not in cdesc:
                    if '秒' in cdesc:
                        a = first_ok(srcs_eff, cdesc)
                    elif len(cdesc) >= 24 or '\n' in cdesc:
                        a = first_ok(srcs_long, cdesc)   # 描述型 desc（种子/作物族）
                    else:
                        a = first_ok(srcs_short, cdesc)  # 通用短句（材料族），邻域无则跳过
                    if a:
                        dl.append('%s\t%s' % (a.replace('\n', '\\n'), cdesc.replace('\n', '\\n')))
                        added += 1
                csp = str(r.get('specialDesc') or '').strip()
                if csp and '|' not in csp:
                    a = first_ok(srcs_long, csp)
                    if a:
                        dl.append('%s\t%s' % (a.replace('\n', '\\n'), csp.replace('\n', '\\n')))
                        added += 1
                if not added:
                    unresolved.append('FIELD_UNRESOLVED %s/%s eff=%d short=%d long=%d cdesc=%s csp=%s'
                                      % (pg_i[1], pre, len(srcs_eff), len(srcs_short), len(srcs_long),
                                         bool(cdesc), bool(csp)))
        dl = list(dict.fromkeys(dl))
        print('fields=%d unresolved=%d' % (len(dl), len(unresolved)))
        for u in unresolved[:15]:
            print(u)
        pairs += dl
    if not dry:
        tgt = out or os.path.join(OUTDIR, '_grp_pairs_%s.txt' % table)
        with open(tgt, 'w', encoding='utf-8', newline='\n') as f:
            f.write('\n'.join(pairs) + '\n')
        print('out=%s lines=%d' % (tgt, len(pairs)))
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
    drop_ds, drop_pool, binds, pos = [], [], [], []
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
        elif x == '--bind':
            i += 1
            binds += args[i].split(',')
        elif x not in ('--dry', '--with-desc'):
            pos.append(x)
        i += 1
    if cmd == 'stat':
        return stat(pos[0], pos[1], pos[2], pos[3] if len(pos) > 3 else None)
    if cmd == 'align':
        return align(pos[0], pos[1], pos[2], pos[3] if len(pos) > 3 else None)
    if cmd == 'scan':
        return scan(pos[0], pos[1], pos[2] if len(pos) > 2 else None)
    if cmd == 'plan':
        return plan(pos[0], pos[1], pos[2], pos[3] if len(pos) > 3 else None, '--dry' in a,
                    drop_ds, drop_pool, binds, '--with-desc' in a)
    print('unknown cmd=%s' % cmd)
    return 2


if __name__ == '__main__':
    sys.exit(main())
