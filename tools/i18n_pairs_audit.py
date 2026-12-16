"""跨版本配对结果审计（只读）——回滚前的复核面。

用法：
  py-run i18n_pairs_audit.py lex --out <abs>/_lex_chs.txt            # 从 tables/Tables/*.json 抽中文串库
  py-run i18n_pairs_audit.py audit --pairs <pairs> --lex <lex> \
        [--sigpairs <_sig_pairs.txt>] [--patch <B.r>] --out <abs>/_audit.tsv
  py-run i18n_pairs_audit.py stats <_audit.tsv>

审计信号（任一命中进 flagged）：
  lex       中文串在数据集词库里没有精确命中（含去色标变体）
  sig_dup   补丁容器里同签名条目 >1（唯一签名段 = 高置信；重复段 = 风险集中区）
  delta     bj-ai 与「唯一签名锚点」的局部中位偏移相差 > 阈值（错位主判据）
  term      jp 含强语义词但 zh 不含其任何预期译法（工种 / 攻防会心 / 层数 / 持续 …）
  elem      属性词集不相等
  kana      zh 里出现假名（必错）
  sig_mis   jp/zh 签名不相等（必错）
  short     jp ≤12 B 且 zh/jp < 0.45（短串被过度压缩）
  zh_dup    同一 zh 被多条 jp 占用（至少一条错）
  no_land   jp 无任何 key 指向「日文（中文）」（多为含「（」被 mkpairs 跳过）
输出 TSV：id score flags lex sig_dup landed_keys jp_offs d ddev ratio jplen zhlen ai bj sig jp zh term_miss
"""
import bisect
import glob
import json
import os
import re
import statistics
import struct
import sys
from collections import Counter

sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\raw\azupro\tools')
from i18n_vstring_unappend import VPool, CUR  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

TABLES = r'D:\Mau\WorkSpace\azupro\raw\azupro\tables\Tables'
HAN = re.compile(r'[\u3400-\u9fff]')
KANA = re.compile(r'[\u3040-\u30ff\u31f0-\u31ff]')
SIG_RE = re.compile(r'\{[^{}]{1,32}\}|<[^<>]{1,48}>|[0-9]+(?:\.[0-9]+)?%?')
TAG_RE = re.compile(r'<[^<>]{1,48}>')

ELEM_JP = {'火': '火', '水': '水', '木': '木', '雷': '雷', '地': '地', '風': '风', '光': '光', '闇': '暗', '無': '无', '氷': '冰'}
ELEM_CN = set('火水木雷地风光暗无冰')

# 只保留「译错必错」的强语义词：每个 jp 词对应一组可接受译法
TERMS = {
    '伐採': ('采伐', '伐木'),
    '採掘': ('采掘', '挖掘'),
    '耕作': ('耕作',),
    '給水': ('浇水', '供水', '洒水'),
    '調理': ('烹饪', '料理'),
    '異彩': ('异彩',),
    '星彩': ('星彩',),
    '攻撃力': ('攻击力', '攻击'),
    '防御力': ('防御力', '防御'),
    '会心率': ('暴击率',),
    '会心ダメージ': ('暴击伤害',),
    '与ダメージ': ('造成伤害', '伤害'),
    '被ダメージ': ('受到伤害', '受伤', '伤害'),
    'HP': ('生命', '血量', 'HP'),
    '効果時間': ('持续',),
    'スタック': ('层', '叠'),
    '命中': ('命中',),
    '回避': ('闪避', '回避'),
    '獲得': ('获得', '得到', '获取', '累计', '完成'),
    '勇気': ('勇气',),
    '洞察': ('洞察',),
    '法力': ('法力',),
    '縁結び': ('结缘',),
    '心眼': ('心眼',),
    '居合': ('居合',),
    '返し刀': ('返技',),
    '制敵': ('制敌',),
    'スタミナ': ('体力', '耐力'),
    'ユニ': ('尤尼',),
    'キボ': ('奇波',),
    '星極': ('星决',),
    '星響': ('星鸣',),
    '星閃': ('星携',),
    '体勢': ('架势',),
    'ブレイク': ('架势', '破坏', 'break'),
    '絆': ('牵绊', '情谊', '羁绊'),
}


def sig_of(s):
    return SIG_RE.findall(s)


def elems_jp(s):
    return set(ELEM_JP[c] for c in s if c in ELEM_JP)


def cmd_lex(args):
    out = args[args.index('--out') + 1] if '--out' in args else os.path.join(os.path.dirname(__file__), '_lex_chs.txt')
    lex = set()
    files = sorted(glob.glob(os.path.join(TABLES, '*.json')))
    n = 0

    def walk(v):
        if isinstance(v, str):
            if HAN.search(v) and len(v) <= 200:
                lex.add(v)
        elif isinstance(v, list):
            for x in v:
                walk(x)
        elif isinstance(v, dict):
            for x in v.values():
                walk(x)

    for fp in files:
        try:
            walk(json.load(open(fp, encoding='utf-8')))
            n += 1
        except Exception as e:
            print('ERR|%s|%s' % (os.path.basename(fp), e))
    lex.discard('')
    open(out, 'w', encoding='utf-8').write('\n'.join(sorted(lex)))
    print('files=%d strings=%d out=%s' % (n, len(lex), out))
    return 0


def load_lex(path):
    if not path or not os.path.isfile(path):
        return set()
    return set(l.rstrip('\n') for l in open(path, encoding='utf-8') if l.strip())


def load_sig_ai(path):
    s = set()
    if not path or not os.path.isfile(path):
        return s
    for line in open(path, encoding='utf-8'):
        p = line.rstrip('\n').split('\t')
        if len(p) >= 3:
            try:
                s.add(int(p[2]))
            except Exception:
                pass
    return s


def b_sig_counts(patch_path):
    if not patch_path or not os.path.isfile(patch_path):
        return None
    p = VPool(patch_path)
    print('patch_loaded|size=%d|strings=%d' % (p.size, p.geom()[2]), flush=True)
    cnt = Counter()
    total = 0
    for i, (key, off, text) in enumerate(p.iter_strings()):
        if i < 1_600_000:
            continue
        if not HAN.search(text) or KANA.search(text) or '\ufffd' in text:
            continue
        toks = sig_of(text)
        if toks:
            cnt['\x01'.join(toks)] += 1
            total += 1
    print('patch_sig_index|H_tail=%d|sig_unique=%d' % (total, len(cnt)), flush=True)
    return cnt


def cmd_audit(args):
    pairs_path = args[args.index('--pairs') + 1]
    lex_path = args[args.index('--lex') + 1] if '--lex' in args else ''
    sig_path = args[args.index('--sigpairs') + 1] if '--sigpairs' in args else ''
    patch_path = args[args.index('--patch') + 1] if '--patch' in args else ''
    out = args[args.index('--out') + 1] if '--out' in args else os.path.join(os.path.dirname(__file__), '_audit.tsv')
    win = int(args[args.index('--window') + 1]) if '--window' in args else 3000
    thr = int(args[args.index('--thresh') + 1]) if '--thresh' in args else 20

    rows = []
    for line in open(pairs_path, encoding='utf-8'):
        if not line.strip():
            continue
        p = line.rstrip('\n').split('\t')
        if len(p) < 2 or not p[0] or not p[1]:
            continue
        rows.append([p[0], p[1], int(p[2]) if len(p) > 2 else -1, int(p[3]) if len(p) > 3 else -1])
    print('pairs=%d' % len(rows))

    lex = load_lex(lex_path)
    sig_ai = load_sig_ai(sig_path)
    sigcnt = b_sig_counts(patch_path)

    # 局部偏移模型：唯一签名对（= 锚点）按 ai 排序，取窗口内中位 delta
    anchors = sorted((ai, bj) for jp, zh, ai, bj in rows if ai in sig_ai)
    ax = [a for a, _ in anchors]
    print('anchors=%d' % len(anchors))

    def local_median(ai):
        lo = bisect.bisect_left(ax, ai - win)
        hi = bisect.bisect_right(ax, ai + win)
        ds = [b - a for a, b in anchors[lo:hi]]
        if not ds:
            return None
        return statistics.median(ds)

    want = {}
    for jp, zh, ai, bj in rows:
        want[jp] = 'jp'
        want[jp + '（' + zh + '）'] = 'disp'

    p = VPool(CUR)
    print('current_loaded|size=%d|strings=%d' % (p.size, p.geom()[2]), flush=True)
    landed_keys = Counter()
    jp_off = {}
    for key, off, text in p.iter_strings():
        t = want.get(text)
        if t == 'disp':
            landed_keys[text] += 1
        elif t == 'jp':
            jp_off.setdefault(text, set()).add(off)

    zhcnt = Counter(zh for _, zh, _, _ in rows)
    out_rows = []
    for idx, (jp, zh, ai, bj) in enumerate(rows):
        disp = jp + '（' + zh + '）'
        flags = []
        lk = landed_keys.get(disp, 0)
        jo = len(jp_off.get(jp, ()))
        jl = len(jp.encode('utf-8'))
        zl = len(zh.encode('utf-8'))
        ratio = zl / float(jl) if jl else 0.0
        sj, sz = sig_of(jp), sig_of(zh)
        if sj != sz:
            flags.append('sig_mis')
        sigkey = '\x01'.join(sj)
        sdup = sigcnt.get(sigkey, 0) if sigcnt is not None else -1
        if sdup > 1:
            flags.append('sig_dup')
        zt = TAG_RE.sub('', zh)
        hit = (zh in lex or zt in lex) if lex else None
        if lex and not hit:
            flags.append('lex')
        tmiss = [jt for jt, cns in TERMS.items() if jt in jp and not any(c in zh for c in cns)]
        if tmiss:
            flags.append('term')
        ea, eb = elems_jp(jp), set(c for c in zh if c in ELEM_CN)
        if ea and ea != eb:
            flags.append('elem')
        if KANA.search(zh):
            flags.append('kana')
        if jl <= 12 and ratio < 0.45:
            flags.append('short')
        if zhcnt[zh] > 1:
            flags.append('zh_dup')
        if lk == 0:
            flags.append('no_land')
        d = bj - ai
        med = local_median(ai)
        ddev = (d - med) if med is not None else 0
        if med is not None and abs(ddev) > thr:
            flags.append('delta')
        score = 0
        for f in flags:
            if f in ('sig_mis', 'kana'):
                score += 5
            elif f in ('delta', 'term', 'elem', 'zh_dup'):
                score += 2
            else:
                score += 1
        out_rows.append([idx, score, ','.join(flags), ('Y' if hit else ('N' if hit is not None else '-')),
                         sdup, lk, jo, d, int(ddev), '%.2f' % ratio, jl, zl, ai, bj,
                         '\x01'.join(sj), jp, zh, ';'.join(tmiss)])
    out_rows.sort(key=lambda r: (-r[1], r[0]))
    hdr = ['id', 'score', 'flags', 'lex', 'sig_dup', 'landed_keys', 'jp_offs', 'd', 'ddev', 'ratio',
           'jplen', 'zhlen', 'ai', 'bj', 'sig', 'jp', 'zh', 'term_miss']
    lines = ['\t'.join(hdr)] + ['\t'.join(str(x) for x in r) for r in out_rows]
    open(out, 'w', encoding='utf-8').write('\n'.join(lines))
    print('out|%s|%d rows' % (out, len(out_rows)))
    return cmd_stats([out])


def cmd_stats(args):
    path = args[0]
    rows = [l.rstrip('\n').split('\t') for l in open(path, encoding='utf-8') if l.strip()]
    hdr, data = rows[0], rows[1:]
    i = {k: j for j, k in enumerate(hdr)}
    fl = Counter()
    lc = Counter()
    for r in data:
        lc[r[i['lex']]] += 1
        for f in r[i['flags']].split(','):
            if f:
                fl[f] += 1
    print('rows=%d lex=%s' % (len(data), dict(lc)))
    print('flags=%s' % dict(fl.most_common()))
    clean = sum(1 for r in data if not r[i['flags']])
    print('clean=%d flagged=%d' % (clean, len(data) - clean))
    devs = sorted(abs(int(r[i['ddev']])) for r in data)
    if devs:
        print('ddev abs p50=%d p90=%d p99=%d max=%d' % (devs[len(devs) // 2], devs[int(len(devs) * .9)],
                                                         devs[int(len(devs) * .99)], devs[-1]))
    return 0


def cmd_review(args):
    """把审计 TSV 压成便于逐条阅读的复核面（按 ai 排序 = 按容器物理顺序）。"""
    path = args[0]
    out = args[args.index('--out') + 1] if '--out' in args else os.path.join(os.path.dirname(__file__), '_audit_review.txt')
    width = int(args[args.index('--width') + 1]) if '--width' in args else 120
    mins = int(args[args.index('--min') + 1]) if '--min' in args else 0
    flagany = args[args.index('--flagany') + 1].split(',') if '--flagany' in args else None
    rows = [l.rstrip('\n').split('\t') for l in open(path, encoding='utf-8') if l.strip()]
    hdr, data = rows[0], rows[1:]
    i = {k: j for j, k in enumerate(hdr)}
    data.sort(key=lambda r: int(r[i['ai']]))
    lines = []
    for r in data:
        if int(r[i['score']]) < mins:
            continue
        if flagany and not (set(flagany) & set(r[i['flags']].split(','))):
            continue
        fl = [f for f in r[i['flags']].split(',') if f and f != 'sig_dup']
        jp = TAG_RE.sub('', r[i['jp']])
        zh = TAG_RE.sub('', r[i['zh']])
        if len(jp) > width:
            jp = jp[:width] + '…'
        if len(zh) > width:
            zh = zh[:width] + '…'
        lines.append('%s\t%s\t%s\t%s' % (r[i['id']], ','.join(fl) or '-', jp, zh))
    open(out, 'w', encoding='utf-8').write('\n'.join(lines))
    print('review|%s|%d lines' % (out, len(lines)))
    return 0


def main():
    a = sys.argv[1:]
    if not a:
        print(__doc__)
        return 2
    if a[0] == 'review':
        return cmd_review(a[1:])
    if a[0] == 'lex':
        return cmd_lex(a[1:])
    if a[0] == 'audit':
        return cmd_audit(a[1:])
    if a[0] == 'stats':
        return cmd_stats(a[1:])
    print('unknown: %s' % a[0])
    return 2


if __name__ == '__main__':
    sys.exit(main())
