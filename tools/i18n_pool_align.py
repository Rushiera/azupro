"""vstring 池通用解析 + 跨版本同序对拍（只读）。

背景（D/12 §三十五）：
  文件 = [8 B 前缀][4112 B AES-CBC → 4096 B keys][@4120 起按 4 KB 块 XOR]
  content[0:24]  = VStringHashWR 头（totalBytes/startPosition/offsetStartPosition/hashStartPosition/bucketsCount/stringsCount）
  文件 totalBytes+24 = VStringWR 头 20 B（totalBytes/startPosition/offsetStartPosition/stringsStartPosition/stringsCount）
  offset 表 @ offsetStartPosition：u32le × N（N = (stringsStartPosition - offsetStartPosition)/4），表项 = 文件绝对偏移
  string = [u32le len][len B UTF-8] @ 表项

与 i18n_vstring_patch.py 的区别：本件**不硬编码**偏移，全部按头部字段求，因此可读补丁容器（另一个版本 / 另一个大小）。

用法：
  py-run i18n_pool_align.py probe <file> [<file>...]
  py-run i18n_pool_align.py list  <file> --limit 40 [--minlen 3] [--maxlen 80] [--from-key 0]
  py-run i18n_pool_align.py pair  <A> <B> --limit 40 [--minlen 3] [--maxlen 80]
  py-run i18n_pool_align.py stats <A> <B>
"""
import os
import struct
import sys

from Crypto.Cipher import AES

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

KEY = bytes.fromhex('c622794f63860f3c6e18132e2f08892aff235ae89110595c1f1e3092c81cf297')
IV = bytes.fromhex('9774562a1898c9f71b4a3a0af29edfeb')
BASE = 4120
BLK = 4096
BATCH = 16 << 20


class Pool(object):
    def __init__(self, path, load_all=True):
        self.path = path
        self.f = open(path, 'rb')
        head = self.f.read(BASE + 4096)
        pt = AES.new(KEY, AES.MODE_CBC, IV).decrypt(head[8:8 + 4112])
        self.keys = pt[:4096]
        self.size = os.path.getsize(path)
        self._cache = {}
        self.plain = self._decrypt_seg(BASE, self.size - BASE) if load_all else b''

    def _mask(self, q0):
        k1 = self.keys[(q0 >> 12) & 0xFF]
        s = (q0 + k1) & 0xFFF
        m = self._cache.get(s)
        if m is None:
            m = self.keys[s:] + self.keys[:s]
            self._cache[s] = m
        return m

    def _decrypt_seg(self, base_off, n):
        self.f.seek(base_off)
        blob = self.f.read(n)
        out = bytearray()
        for off in range(0, n, BATCH):
            take = min(BATCH, n - off)
            q0 = base_off + off
            seg = blob[off:off + take]
            m = bytearray(take)
            for bo in range(0, take, BLK):
                lnb = min(BLK, take - bo)
                m[bo:bo + lnb] = self._mask(q0 + bo)[:lnb]
            val = int.from_bytes(seg, 'little') ^ int.from_bytes(bytes(m), 'little')
            out += val.to_bytes(take, 'little')
        return bytes(out)

    def hdr(self):
        return struct.unpack_from('<6I', self.plain, 0)

    def vswr(self):
        # VStringWR 头 = HashWR.startPosition + HashWR.totalBytes（文件绝对），20 B：totalBytes/start/offset/stringsStart/stringsCount
        h = self.hdr()
        return struct.unpack_from('<5I', self.plain, h[1] + h[0] - BASE)

    def geom(self):
        v = self.vswr()
        ostart, sstart = v[2], v[3]
        n = v[4]
        return ostart, sstart, n

    def iter_strings(self):
        ostart, sstart, n = self.geom()
        obase = ostart - BASE
        plain = self.plain
        limit = len(plain)
        for key in range(n):
            off = struct.unpack_from('<I', plain, obase + key * 4)[0]
            rel = off - BASE
            if rel < 0 or rel + 4 >= limit:
                continue
            ln = struct.unpack_from('<I', plain, rel)[0]
            if ln == 0 or ln > 8192 or rel + 4 + ln > limit:
                continue
            yield key, off, ln, plain[rel + 4:rel + 4 + ln]


def kind(s):
    if any(0x3040 <= ord(c) <= 0x30FF or 0x31F0 <= ord(c) <= 0x31FF for c in s):
        return 'K'   # kana
    if any(0x3400 <= ord(c) <= 0x9FFF for c in s):
        return 'H'   # han
    if s.isascii():
        return 'A'
    return 'O'


def probe(path):
    p = Pool(path, load_all=False)
    # 先解 content 头部 64 KB 读 HashWR 头，再按 totalBytes 解到 VStringWR 头之后
    p.plain = p._decrypt_seg(BASE, min(p.size - BASE, 65536))
    hdr = p.hdr()
    tb = hdr[0]
    need = tb + 24 + 64
    p.plain = p._decrypt_seg(BASE, min(p.size - BASE, need - BASE + 4096))
    print('%s\n  size=%d\n  hashwr=%s' % (path, p.size, hdr))
    try:
        v = p.vswr()
        print('  vswr  =%s' % (v,))
        ostart, sstart, n = p.geom()
        print('  offset_table@%d  entries=%d  strings@%d  strings_len=%d'
              % (ostart, n, sstart, p.size - sstart))
    except Exception as e:
        print('  vswr  ERR %s' % e)
    p.f.close()


def load(path):
    return Pool(path, load_all=True)


def cmd_list(args):
    path = args[0]
    o = {'limit': 40, 'minlen': 3, 'maxlen': 80, 'from': 0}
    for a in args[1:]:
        k, _, v = a[2:].partition('=')
        if k in o:
            o[k] = int(v)
    p = load(path)
    print('size=%d hdr=%s vswr=%s geom=%s' % (p.size, p.hdr(), p.vswr(), p.geom()))
    seq = []
    for key, off, ln, b in p.iter_strings():
        seq.append((off, key, ln, b))
    seq.sort()
    print('refs=%d (unique_off=%d)' % (len(seq), len(set(x[0] for x in seq))))
    shown = 0
    for i, (off, key, ln, b) in enumerate(seq):
        if i < o['from'] or shown >= o['limit'] or not (o['minlen'] <= ln <= o['maxlen']):
            continue
        shown += 1
        print('#%-8d off=%-11d key=%-8d len=%-4d %s %s'
              % (i, off, key, ln, kind(b.decode('utf-8', 'replace')), b.decode('utf-8', 'replace')[:70]))
    return 0


def cmd_pair(args):
    a, b = args[0], args[1]
    o = {'limit': 40, 'minlen': 3, 'maxlen': 80, 'dump': ''}
    rest = args[2:]
    i = 0
    while i < len(rest):
        x = rest[i]
        if x.startswith('--'):
            k = x[2:]
            if '=' in k:
                k, _, v = k.partition('=')
            elif i + 1 < len(rest):
                i += 1
                v = rest[i]
            else:
                v = ''
            if k in o:
                o[k] = v if k == 'dump' else int(v)
        i += 1
    A = load(a)
    B = load(b)
    sa = sorted(((off, key, ln, bb) for key, off, ln, bb in A.iter_strings()))
    sb = sorted(((off, key, ln, bb) for key, off, ln, bb in B.iter_strings()))
    print('A refs=%d  B refs=%d' % (len(sa), len(sb)))
    n = min(len(sa), len(sb))
    shown = 0
    agreeK = agreeH = 0
    for i in range(n):
        xa, xb = sa[i], sb[i]
        if not (o['minlen'] <= xa[2] <= o['maxlen'] and o['minlen'] <= xb[2] <= o['maxlen']):
            continue
        ta = xa[3].decode('utf-8', 'replace')
        tb2 = xb[3].decode('utf-8', 'replace')
        ka, kb = kind(ta), kind(tb2)
        if ka == kb:
            agreeK += 1
        if ka in ('K',) and kb in ('H',):
            agreeH += 1
        if shown < o['limit']:
            shown += 1
            print('#%-8d %s %-45s | %s %s' % (i, ka, ta[:44], kb, tb2[:44]))
    print('same_kind=%d  kana->han=%d  shown=%d' % (agreeK, agreeH, shown))
    return 0


def cmd_stats(args):
    a, b = args[0], args[1]
    for tag, path in (('A', a), ('B', b)):
        p = load(path)
        seq = sorted(((off, key, ln, bb) for key, off, ln, bb in p.iter_strings()))
        cnt = {'K': 0, 'H': 0, 'A': 0, 'O': 0}
        total = 0
        lens = []
        for off, key, ln, bb in seq:
            total += 1
            try:
                s = bb.decode('utf-8')
            except UnicodeDecodeError:
                s = bb.decode('utf-8', 'replace')
            cnt[kind(s)] += 1
            lens.append(ln)
        lens.sort()
        print('%s %s\n  size=%d refs=%d unique=%d kind=%s  len_p50=%d p90=%d max=%d'
              % (tag, path, p.size, total, len(set(x[0] for x in seq)), cnt,
                 lens[len(lens)//2], lens[int(len(lens)*0.9)], lens[-1]))
    return 0


def cmd_dump(args):
    path, off = args[0], int(args[1], 0)
    count = 32
    if '--count' in args:
        count = int(args[args.index('--count') + 1])
    p = Pool(path, load_all=False)
    rel = off - BASE
    blk = (rel // 4096) * 4096
    start = BASE + blk
    need = (rel - blk) + count * 4 + 64
    p.plain = p._decrypt_seg(start, min(p.size - start, ((need // 4096) + 2) * 4096))
    idx = rel - blk
    print('%s @%d (block-aligned read, plain idx=%d)' % (path, off, idx))
    for i in range(count):
        v = struct.unpack_from('<I', p.plain, idx + i * 4)[0]
        print('  +%-6d %-12d 0x%08x' % (i * 4, v, v))
    return 0


def cmd_findtable(args):
    path = args[0]
    o = {'from': 0, 'to': 0, 'min': 30_000_000}
    for a in args[1:]:
        k, _, v = a[2:].partition('=')
        if k in o:
            o[k] = int(v, 0)
    p = Pool(path, load_all=False)
    p.plain = p._decrypt_seg(BASE, min(p.size - BASE, 65536))
    tb = p.hdr()[0]
    lo = o['from'] or (tb - (1 << 20))
    hi = o['to'] or (tb + (8 << 20))
    # 对齐到 (BASE + 4096k)
    lo = BASE + ((lo - BASE) // 4096) * 4096
    hi = min(BASE + ((hi - BASE) // 4096) * 4096, p.size)
    n = hi - lo
    seg = p._decrypt_seg(lo, n)
    size = p.size
    rows = []
    for bo in range(0, n - 4096, 4096):
        vals = struct.unpack_from('<1024I', seg, bo)
        good = sum(1 for v in vals if o['min'] <= v <= size - 8)
        rows.append((good, lo + bo))
    rows.sort(reverse=True)
    print('%s tb=%d scanned=[%d,%d) blocks=%d' % (path, tb, lo, hi, len(rows)))
    for good, off in rows[:12]:
        print('  block@%-12d good=%d/1024' % (off, good))
    # 细化：找 top 块内 u32 序列的连续合法起点
    if rows:
        good, off = rows[0]
        seg2 = p._decrypt_seg(off, 4096)
        vals = struct.unpack_from('<1024I', seg2, 0)
        for i in range(0, 1024):
            if o['min'] <= vals[i] <= size - 8:
                print('  first_good_u32@%d idx=%d val=%d' % (off, i, vals[i]))
                break
    return 0


def cmd_findstr(args):
    path = args[0]
    o = {'hex': '', 'limit': 10, 'ctx': 24}
    for a in args[1:]:
        k, _, v = a[2:].partition('=')
        if k in o:
            o[k] = v if k == 'hex' else int(v)
    needle = bytes.fromhex(o['hex'])
    p = Pool(path, load_all=True)
    plain = p.plain
    print('%s size=%d needle=%s' % (path, p.size, needle))
    pos = -1
    n = 0
    while n < o['limit']:
        pos = plain.find(needle, pos + 1)
        if pos < 0:
            break
        n += 1
        fileoff = pos + BASE
        # 若前 4 B 恰是 len，则这是字符串起点
        pre = struct.unpack_from('<I', plain, pos - 4)[0] if pos >= 4 else -1
        print('  #%d file=%-11d len_field_before=%-6d matches_len=%s'
              % (n, fileoff, pre, pre == len(needle)))
        ctx = plain[max(0, pos - 8):pos + len(needle) + 12]
        print('     ctx=%s' % ctx.decode('utf-8', 'replace').replace('\n', ' '))
    print('total_hits=%d' % n)
    return 0


def load_seq(path):
    p = load(path)
    seq = sorted(((off, key, ln, bb) for key, off, ln, bb in p.iter_strings()))
    return p, seq


def cmd_anchor(args):
    a, b = args[0], args[1]
    o = {'limit': 40, 'minlen': 8, 'maxlen': 120, 'sample': 30}
    rest = args[2:]
    i = 0
    while i < len(rest):
        x = rest[i]
        if x.startswith('--'):
            k = x[2:]
            if '=' in k:
                k, _, v = k.partition('=')
            elif i + 1 < len(rest):
                i += 1
                v = rest[i]
            else:
                v = ''
            if k in o:
                o[k] = int(v)
        i += 1
    pa, sa = load_seq(a)
    pb, sb = load_seq(b)
    print('A refs=%d size=%d' % (len(sa), pa.size))
    print('B refs=%d size=%d' % (len(sb), pb.size))
    adict = {}
    for idx, (off, key, ln, bb) in enumerate(sa):
        if o['minlen'] <= ln <= o['maxlen'] and bb.isascii():
            adict[bb] = idx if bb not in adict else -1
    anchors = []
    for j, (off, key, ln, bb) in enumerate(sb):
        if o['minlen'] <= ln <= o['maxlen'] and bb.isascii():
            ai = adict.get(bb)
            if ai is not None and ai >= 0:
                anchors.append((j, ai))
    print('anchors=%d' % len(anchors))
    if not anchors:
        return 1
    # 段：delta 连续区段
    segs = []
    for j, ai in anchors:
        d = ai - j
        if not segs or segs[-1][2] != d:
            segs.append([j, j, d])
        else:
            segs[-1][1] = j
    deltas = [s[2] for s in segs]
    from collections import Counter
    print('segs=%d delta_top=%s' % (len(segs), Counter(deltas).most_common(8)))
    print('seg_len p50=%d p90=%d max=%d' % (
        sorted(s[1] - s[0] for s in segs)[len(segs) // 2],
        sorted(s[1] - s[0] for s in segs)[int(len(segs) * 0.9)],
        max(s[1] - s[0] for s in segs)))
    if o['sample']:
        print('\n-- segments (first %d) --' % o['sample'])
        for s in segs[:o['sample']]:
            print('  B[%d..%d] delta=%d' % (s[0], s[1], s[2]))
    return 0


def build_anchor_index(pa, sa, pb, sb, minlen=8, maxlen=120):
    adict = {}
    for idx, (off, key, ln, bb) in enumerate(sa):
        if minlen <= ln <= maxlen and bb.isascii():
            adict[bb] = idx if bb not in adict else -1
    anchors = []
    for j, (off, key, ln, bb) in enumerate(sb):
        if minlen <= ln <= maxlen and bb.isascii():
            ai = adict.get(bb)
            if ai is not None and ai >= 0:
                anchors.append((j, ai))
    segs = []
    for j, ai in anchors:
        d = ai - j
        if not segs or segs[-1][2] != d:
            segs.append([j, j, d])
        else:
            segs[-1][1] = j
    return anchors, segs


def cmd_cjk(args):
    import bisect
    a, b = args[0], args[1]
    o = {'limit': 40, 'minlen': 2, 'maxlen': 200, 'out': '', 'pair': 'KH', 'from': 0, 'to': 0, 'diff': 0}
    rest = args[2:]
    i = 0
    while i < len(rest):
        x = rest[i]
        if x.startswith('--'):
            k = x[2:]
            if '=' in k:
                k, _, v = k.partition('=')
            elif i + 1 < len(rest):
                i += 1
                v = rest[i]
            else:
                v = ''
            if k in o:
                o[k] = v if k in ('out', 'pair') else int(v)
        i += 1
    pa, sa = load_seq(a)
    pb, sb = load_seq(b)
    anchors, segs = build_anchor_index(pa, sa, pb, sb)
    print('anchors=%d segs=%d' % (len(anchors), len(segs)))
    starts = [s[0] for s in segs]

    def d_at(j):
        k = bisect.bisect_right(starts, j) - 1
        if k < 0:
            k = 0
        return segs[k][2]

    from collections import Counter
    st = Counter()
    samples = []
    lines = []
    want = o['pair']
    lo = o['from'] * 100000 if o['from'] else 0
    hi = o['to'] * 100000 if o['to'] else len(sb)
    for j, (off, key, ln, bb) in enumerate(sb):
        if j < lo or j >= hi:
            continue
        if not (o['minlen'] <= ln <= o['maxlen']):
            continue
        s = bb.decode('utf-8', 'replace')
        if kind(s) != 'H':
            continue
        ai = j + d_at(j)
        if not (0 <= ai < len(sa)):
            st['out_of_range'] += 1
            continue
        at = sa[ai][3].decode('utf-8', 'replace')
        ka = kind(at)
        st[ka] += 1
        if o['diff'] and at == s:
            continue
        if (ka + 'H' == want) or want == 'any':
            lines.append('%s\t%s\t%d\t%d' % (at, s, ai, j))
            if len(samples) < o['limit']:
                samples.append((j, at, s))
    print('B_han_total=%d partner_kind=%s' % (sum(st.values()), dict(st)))
    for j, at, s in samples:
        print('  B[%d] A=%-40s | B=%-40s' % (j, at[:38], s[:38]))
    if o['out']:
        open(o['out'], 'w', encoding='utf-8').write('\n'.join(lines))
        print('out|%s|%d lines' % (o['out'], len(lines)))
    return 0


def cmd_diag(args):
    import bisect
    a, b = args[0], args[1]
    o = {'bkt': 100000, 'minlen': 2, 'maxlen': 200}
    rest = args[2:]
    i = 0
    while i < len(rest):
        x = rest[i]
        if x.startswith('--'):
            k = x[2:]
            if '=' in k:
                k, _, v = k.partition('=')
            elif i + 1 < len(rest):
                i += 1
                v = rest[i]
            else:
                v = ''
            if k in o:
                o[k] = int(v)
        i += 1
    pa, sa = load_seq(a)
    pb, sb = load_seq(b)
    anchors, segs = build_anchor_index(pa, sa, pb, sb)
    starts = [s[0] for s in segs]

    def d_at(j):
        k = bisect.bisect_right(starts, j) - 1
        return segs[max(0, k)][2]

    from collections import Counter
    bk = o['bkt']
    han = Counter()
    part = Counter()
    anch = Counter()
    for aj, ai in anchors:
        anch[aj // bk] += 1
    for j, (off, key, ln, bb) in enumerate(sb):
        if not (o['minlen'] <= ln <= o['maxlen']):
            continue
        s = bb.decode('utf-8', 'replace')
        if kind(s) != 'H':
            continue
        han[j // bk] += 1
        ai = j + d_at(j)
        if not (0 <= ai < len(sa)):
            part[(j // bk, 'out')] += 1
            continue
        at = sa[ai][3].decode('utf-8', 'replace')
        ka = kind(at)
        part[(j // bk, ka)] += 1
        if ka == 'H':
            part[(j // bk, 'Hneq' if at != s else 'Hsame')] += 1
    nb = (len(sb) + bk - 1) // bk
    print('bucket=%d buckets=%d' % (bk, nb))
    print('%-6s %-8s %-8s %-8s %-8s %-8s %-8s %-8s %s' % ('bkt', 'anchors', 'Bhan', 'A->K', 'A->H', 'Hneq', 'Hsame', 'A->A', 'out'))
    for k in range(nb):
        print('%-6d %-8d %-8d %-8d %-8d %-8d %-8d %-8d %d'
              % (k, anch[k], han[k], part[(k, 'K')], part[(k, 'H')], part[(k, 'Hneq')], part[(k, 'Hsame')], part[(k, 'A')], part[(k, 'out')]))
    return 0


def cmd_anchors_at(args):
    a, b = args[0], args[1]
    o = {'from': 0, 'to': 0}
    rest = args[2:]
    i = 0
    while i < len(rest):
        x = rest[i]
        if x.startswith('--'):
            k = x[2:]
            if '=' in k:
                k, _, v = k.partition('=')
            elif i + 1 < len(rest):
                i += 1
                v = rest[i]
            else:
                v = ''
            if k in o:
                o[k] = int(v)
        i += 1
    pa, sa = load_seq(a)
    pb, sb = load_seq(b)
    anchors, segs = build_anchor_index(pa, sa, pb, sb)
    lo, hi = o['from'], o['to'] or o['from'] + 400
    print('anchors=%d in [%d,%d)' % (len(anchors), lo, hi))
    for j, ai in anchors:
        if lo <= j < hi:
            at = sa[ai][3].decode('utf-8', 'replace')
            bt = sb[j][3].decode('utf-8', 'replace')
            print('  j=%-8d ai=%-8d delta=%-5d %-30s | %-30s' % (j, ai, ai - j, at[:28], bt[:28]))
    return 0


HAN = None


def han_set(s):
    return set(c for c in s if 0x3400 <= ord(c) <= 0x9FFF or 0xF900 <= ord(c) <= 0xFAFF)


def jacc(a, b):
    ha, hb = han_set(a), han_set(b)
    if not ha or not hb:
        return 0.0
    inter = len(ha & hb)
    return inter / float(len(ha | hb))


def cmd_match(args):
    import bisect
    a, b = args[0], args[1]
    o = {'limit': 40, 'minlen': 2, 'maxlen': 200, 'from': 0, 'to': 0, 'win': 20, 'minscore': 0.25, 'out': '', 'hist': 1}
    rest = args[2:]
    i = 0
    while i < len(rest):
        x = rest[i]
        if x.startswith('--'):
            k = x[2:]
            if '=' in k:
                k, _, v = k.partition('=')
            elif i + 1 < len(rest):
                i += 1
                v = rest[i]
            else:
                v = ''
            if k in o:
                o[k] = v if k in ('out',) else (float(v) if k == 'minscore' else int(v))
        i += 1
    pa, sa = load_seq(a)
    pb, sb = load_seq(b)
    anchors, segs = build_anchor_index(pa, sa, pb, sb)
    starts = [s[0] for s in segs]

    def d_at(j):
        k = bisect.bisect_right(starts, j) - 1
        return segs[max(0, k)][2]

    lo = o['from'] * 100000 if o['from'] else 0
    hi = o['to'] * 100000 if o['to'] else len(sb)
    from collections import Counter
    hist = Counter()
    samples = []
    lines = []
    n_cand = 0
    n_ok = 0
    for j in range(lo, min(hi, len(sb))):
        off, key, ln, bb = sb[j]
        if not (o['minlen'] <= ln <= o['maxlen']):
            continue
        s = bb.decode('utf-8', 'replace')
        if kind(s) != 'H':
            continue
        ai = j + d_at(j)
        if not (0 <= ai < len(sa)):
            continue
        n_cand += 1
        best = (-1.0, '', -1)
        k0 = max(0, ai - o['win'])
        k1 = min(len(sa), ai + o['win'] + 1)
        for k in range(k0, k1):
            at = sa[k][3].decode('utf-8', 'replace')
            if kind(at) == 'A':
                continue
            sc = jacc(at, s)
            if sc > best[0]:
                best = (sc, at, k)
        bkt_score = int(best[0] * 10) / 10.0
        hist[bkt_score] += 1
        if best[0] >= o['minscore'] and best[0] < 9:
            n_ok += 1
            lines.append('%s\t%s\t%.3f\t%d\t%d' % (best[1], s, best[0], best[2], j))
            if len(samples) < o['limit']:
                samples.append((j, best[1], s, best[0], best[2] - ai))
    print('B_han_candidates=%d matched>=%s=%d' % (n_cand, o['minscore'], n_ok))
    if o['hist']:
        print('score_hist=%s' % sorted(hist.items()))
    for j, at, s, sc, drift in samples:
        print('  B[%d] sc=%.2f drift=%+d %-36s | %-36s' % (j, sc, drift, at[:34], s[:34]))
    if o['out']:
        open(o['out'], 'w', encoding='utf-8').write('\n'.join(lines))
        print('out|%s|%d lines' % (o['out'], len(lines)))
    return 0


def cmd_bstat(args):
    path = args[0]
    o = {'bkt': 100000}
    rest = args[1:]
    i = 0
    while i < len(rest):
        x = rest[i]
        if x.startswith('--'):
            k = x[2:]
            if '=' in k:
                k, _, v = k.partition('=')
            elif i + 1 < len(rest):
                i += 1
                v = rest[i]
            else:
                v = ''
            if k in o:
                o[k] = int(v)
        i += 1
    p, seq = load_seq(path)
    from collections import Counter
    cnt = Counter()
    bad = 0
    for j, (off, key, ln, bb) in enumerate(seq):
        s = bb.decode('utf-8', 'replace')
        if '\ufffd' in s:
            cnt[(j // o['bkt'], 'U')] += 1
            bad += 1
            continue
        cnt[(j // o['bkt'], kind(s))] += 1
    nb = (len(seq) + o['bkt'] - 1) // o['bkt']
    print('%s refs=%d bkt=%d buckets=%d bad_utf8=%d' % (path, len(seq), o['bkt'], nb, bad))
    print('%-6s %-8s %-8s %-8s %-8s %s' % ('bkt', 'K', 'H', 'A', 'U', 'O'))
    for k in range(nb):
        print('%-6d %-8d %-8d %-8d %-8d %d' % (k, cnt[(k, 'K')], cnt[(k, 'H')], cnt[(k, 'A')], cnt[(k, 'U')], cnt[(k, 'O')]))
    return 0


def cmd_kht(args):
    a, b = args[0], args[1]
    o = {'limit': 40, 'from': 0, 'to': 0, 'step': 0, 'bstart': 1600000}
    rest = args[2:]
    i = 0
    while i < len(rest):
        x = rest[i]
        if x.startswith('--'):
            k = x[2:]
            if '=' in k:
                k, _, v = k.partition('=')
            elif i + 1 < len(rest):
                i += 1
                v = rest[i]
            else:
                v = ''
            if k in o:
                o[k] = int(v)
        i += 1
    pa, sa = load_seq(a)
    pb, sb = load_seq(b)
    ak = []
    for i, (off, key, ln, bb) in enumerate(sa):
        s = bb.decode('utf-8', 'replace')
        if '\ufffd' in s:
            continue
        if kind(s) == 'K':
            ak.append((i, s))
    bh = []
    for j, (off, key, ln, bb) in enumerate(sb):
        if j < o['bstart']:
            continue
        s = bb.decode('utf-8', 'replace')
        if '\ufffd' in s:
            continue
        if kind(s) == 'H':
            bh.append((j, s))
    print('A_K=%d  B_H_tail=%d' % (len(ak), len(bh)))
    n = min(len(ak), len(bh))
    step = o['step'] or max(1, n // o['limit'])
    shown = 0
    i = o['from']
    while i < n and shown < o['limit']:
        if o['to'] and i >= o['to']:
            break
        ai, at = ak[i]
        bj, bs = bh[i]
        print('  i=%-6d A[%d]=%-40s | B[%d]=%-40s' % (i, ai, at[:38], bj, bs[:38]))
        shown += 1
        i += step
    return 0


TOK = None


def sig_of(s, min_tok=1):
    import re
    m = re.findall(r'\{[^{}]{1,32}\}|<[^<>]{1,48}>|[0-9]+(?:\.[0-9]+)?%?', s)
    return m


def build_lang_sets(sa, sb, bstart=1600000):
    ak = []
    for i, (off, key, ln, bb) in enumerate(sa):
        s = bb.decode('utf-8', 'replace')
        if '\ufffd' in s:
            continue
        if kind(s) == 'K':
            ak.append((i, s))
    bh = []
    for j, (off, key, ln, bb) in enumerate(sb):
        if j < bstart:
            continue
        s = bb.decode('utf-8', 'replace')
        if '\ufffd' in s:
            continue
        if kind(s) == 'H':
            bh.append((j, s))
    return ak, bh


def cmd_sig(args):
    a, b = args[0], args[1]
    o = {'limit': 40, 'bstart': 1600000, 'out': '', 'minlen': 2, 'maxlen': 300, 'lo': 0.35, 'hi': 1.8}
    rest = args[2:]
    i = 0
    while i < len(rest):
        x = rest[i]
        if x.startswith('--'):
            k = x[2:]
            if '=' in k:
                k, _, v = k.partition('=')
            elif i + 1 < len(rest):
                i += 1
                v = rest[i]
            else:
                v = ''
            if k in o:
                o[k] = v if k == 'out' else (float(v) if k in ('lo', 'hi') else int(v))
        i += 1
    pa, sa = load_seq(a)
    pb, sb = load_seq(b)
    ak, bh = build_lang_sets(sa, sb, o['bstart'])
    print('A_K=%d B_H_tail=%d' % (len(ak), len(bh)))
    # A: sig -> list of (idx, s, tokcount)
    amap = {}
    a_sig_cnt = 0
    for ai, s in ak:
        toks = sig_of(s)
        if not toks:
            continue
        a_sig_cnt += 1
        key = '\x01'.join(toks)
        amap.setdefault(key, []).append((ai, s, len(toks)))
    b_sig_cnt = 0
    bmap = {}
    for bj, s in bh:
        toks = sig_of(s)
        if not toks:
            continue
        b_sig_cnt += 1
        key = '\x01'.join(toks)
        bmap.setdefault(key, []).append((bj, s, len(toks)))
    print('A_K_with_sig=%d (%.1f%%)  B_H_with_sig=%d (%.1f%%)'
          % (a_sig_cnt, 100.0 * a_sig_cnt / max(1, len(ak)), b_sig_cnt, 100.0 * b_sig_cnt / max(1, len(bh))))
    pairs = []
    for key, alist in amap.items():
        blist = bmap.get(key)
        if not blist:
            continue
        if len(alist) == 1 and len(blist) == 1:
            ai, astr, atc = alist[0]
            bj, bstr, btc = blist[0]
            la = len(astr.encode('utf-8'))
            lb = len(bstr.encode('utf-8'))
            if la < 4 or lb < 4:
                continue
            ratio = lb / float(la)
            if o['lo'] <= ratio <= o['hi']:
                pairs.append((ai, astr, bj, bstr, atc, ratio))
    print('unique_sig_pairs=%d' % len(pairs))
    pairs.sort()
    for ai, astr, bj, bstr, atc, ratio in pairs[:o['limit']]:
        print('  A[%d]=%-38s | B[%d]=%-38s toks=%d r=%.2f'
              % (ai, astr[:36].replace('\n', ' '), bj, bstr[:36].replace('\n', ' '), atc, ratio))
    if o['out']:
        lines = ['%s\t%s\t%d\t%d\t%.2f' % (astr, bstr, ai, bj, ratio) for ai, astr, bj, bstr, atc, ratio in pairs]
        open(o['out'], 'w', encoding='utf-8').write('\n'.join(lines))
        print('out|%s|%d lines' % (o['out'], len(lines)))
    return 0


def cmd_mono(args):
    path = args[0]
    rows = []
    for line in open(path, encoding='utf-8'):
        p = line.rstrip('\n').split('\t')
        if len(p) < 5:
            continue
        rows.append((int(p[2]), int(p[3])))
    rows.sort()
    print('rows=%d' % len(rows))
    viol = 0
    prev = -1
    for ai, bj in rows:
        if bj <= prev:
            viol += 1
        prev = bj
    d = [bj - ai for ai, bj in rows]
    d.sort()
    print('monotonic_violations=%d' % viol)
    print('delta min=%d p10=%d p50=%d p90=%d max=%d' % (d[0], d[len(d)//10], d[len(d)//2], d[int(len(d)*0.9)], d[-1]))
    # 分段：delta 变化处
    segs = 0
    last = None
    for ai, bj in rows:
        v = bj - ai
        if last is None or abs(v - last) > 1:
            segs += 1
        last = v
    print('delta_breakpoints=%d' % segs)
    return 0


def cmd_interp(args):
    import bisect
    a, b, anchorfile = args[0], args[1], args[2]
    o = {'limit': 40, 'out': '', 'lo': 0.35, 'hi': 1.8, 'win': 8, 'minlen': 3, 'bstart': 1600000, 'amode': 'K'}
    rest = args[3:]
    i = 0
    while i < len(rest):
        x = rest[i]
        if x.startswith('--'):
            k = x[2:]
            if '=' in k:
                k, _, v = k.partition('=')
            elif i + 1 < len(rest):
                i += 1
                v = rest[i]
            else:
                v = ''
            if k in o:
                o[k] = v if k in ('out', 'amode') else (float(v) if k in ('lo', 'hi') else int(v))
        i += 1
    pa, sa = load_seq(a)
    pb, sb = load_seq(b)
    anchors = []
    for line in open(anchorfile, encoding='utf-8'):
        p = line.rstrip('\n').split('\t')
        if len(p) >= 5:
            anchors.append((int(p[2]), int(p[3])))
    anchors.sort()
    ax = [x[0] for x in anchors]
    ay = [x[1] for x in anchors]
    print('anchors=%d' % len(anchors))

    def est(ai):
        k = bisect.bisect_left(ax, ai)
        if k <= 0:
            return ay[0] + (ai - ax[0])
        if k >= len(ax):
            return ay[-1] + (ai - ax[-1])
        a0, b0 = ax[k - 1], ay[k - 1]
        a1, b1 = ax[k], ay[k]
        if a1 == a0:
            return b0
        return b0 + (ai - a0) * (b1 - b0) / float(a1 - a0)

    ak = []
    for i, (off, key, ln, bb) in enumerate(sa):
        s = bb.decode('utf-8', 'replace')
        if '\ufffd' in s:
            continue
        if o['amode'] == 'K':
            ok = kind(s) == 'K'
        else:
            ok = kind(s) in ('K', 'H')
        if ok and ln >= o['minlen']:
            ak.append((i, s, ln))
    bh = []
    for j, (off, key, ln, bb) in enumerate(sb):
        if j < o['bstart']:
            continue
        s = bb.decode('utf-8', 'replace')
        if '\ufffd' in s:
            continue
        if kind(s) == 'H' and ln >= o['minlen']:
            bh.append((j, s, ln))
    bx = [x[0] for x in bh]
    print('A_nonascii=%d B_H=%d' % (len(ak), len(bh)))
    used = set()
    pairs = []
    for ai, astr, la in ak:
        e = est(ai)
        k = bisect.bisect_left(bx, int(e))
        best = None
        for kk in range(max(0, k - o['win']), min(len(bh), k + o['win'] + 1)):
            bj, bstr, lb = bh[kk]
            if bj in used:
                continue
            dist = abs(bj - e)
            ratio = lb / float(la)
            if not (o['lo'] <= ratio <= o['hi']):
                continue
            if best is None or dist < best[0]:
                best = (dist, bj, bstr, lb, ratio)
        if best is not None and best[0] <= o['win']:
            used.add(best[1])
            pairs.append((ai, astr, best[1], best[2], best[4]))
    print('pairs=%d' % len(pairs))
    for ai, astr, bj, bstr, ratio in pairs[:o['limit']]:
        print('  A[%d]=%-36s | B[%d]=%-36s r=%.2f' % (ai, astr[:34].replace('\n', ' '), bj, bstr[:34].replace('\n', ' '), ratio))
    if o['out']:
        open(o['out'], 'w', encoding='utf-8').write(
            '\n'.join('%s\t%s\t%d\t%d\t%.2f' % (astr, bstr, ai, bj, r) for ai, astr, bj, bstr, r in pairs))
        print('out|%s|%d lines' % (o['out'], len(pairs)))
    return 0


def cmd_segstat(args):
    import bisect
    a, b, anchorfile = args[0], args[1], args[2]
    o = {'limit': 30, 'out': '', 'bstart': 1600000, 'tol': 0}
    rest = args[3:]
    i = 0
    while i < len(rest):
        x = rest[i]
        if x.startswith('--'):
            k = x[2:]
            if '=' in k:
                k, _, v = k.partition('=')
            elif i + 1 < len(rest):
                i += 1
                v = rest[i]
            else:
                v = ''
            if k in o:
                o[k] = v if k == 'out' else int(v)
        i += 1
    pa, sa = load_seq(a)
    pb, sb = load_seq(b)
    ak = []
    for i, (off, key, ln, bb) in enumerate(sa):
        s = bb.decode('utf-8', 'replace')
        if '\ufffd' in s:
            continue
        if kind(s) == 'K':
            ak.append((i, s))
    bh = []
    for j, (off, key, ln, bb) in enumerate(sb):
        if j < o['bstart']:
            continue
        s = bb.decode('utf-8', 'replace')
        if '\ufffd' in s:
            continue
        if kind(s) == 'H':
            bh.append((j, s))
    anchors = []
    for line in open(anchorfile, encoding='utf-8'):
        p = line.rstrip('\n').split('\t')
        if len(p) >= 5:
            anchors.append((int(p[2]), int(p[3])))
    anchors.sort()
    # 只保留单调锚点（剔除 bj 非递增）
    mono = []
    prev = -1
    for ai, bj in anchors:
        if bj > prev:
            mono.append((ai, bj))
            prev = bj
    print('anchors=%d monotonic=%d' % (len(anchors), len(mono)))
    ax = [x[0] for x in ak]
    bx = [x[0] for x in bh]
    pairs = []
    eq_segs = 0
    eq_items = 0
    tot_items = 0
    for k in range(len(mono) - 1):
        a0, b0 = mono[k]
        a1, b1 = mono[k + 1]
        ia = bisect.bisect_left(ax, a1) - bisect.bisect_right(ax, a0)
        ib = bisect.bisect_left(bx, b1) - bisect.bisect_right(bx, b0)
        if ia <= 0 or ib <= 0:
            continue
        tot_items += ia
        if abs(ia - ib) <= o['tol']:
            eq_segs += 1
            eq_items += ia
            for kk in range(ia):
                pa_i = bisect.bisect_right(ax, a0) + kk
                pb_i = bisect.bisect_right(bx, b0) + kk
                pairs.append((ak[pa_i][0], ak[pa_i][1], bh[pb_i][0], bh[pb_i][1]))
    print('segments=%d eq_segs=%d eq_items=%d tot_items=%d (%.1f%%) pairs=%d'
          % (len(mono) - 1, eq_segs, eq_items, tot_items, 100.0 * eq_items / max(1, tot_items), len(pairs)))
    for ai, astr, bj, bstr in pairs[:o['limit']]:
        print('  A[%d]=%-36s | B[%d]=%-36s' % (ai, astr[:34].replace('\n', ' '), bj, bstr[:34].replace('\n', ' ')))
    if o['out']:
        open(o['out'], 'w', encoding='utf-8').write(
            '\n'.join('%s\t%s\t%d\t%d' % (x[1], x[3], x[0], x[2]) for x in pairs))
        print('out|%s|%d lines' % (o['out'], len(pairs)))
    return 0


def cmd_verifysig(args):
    path = args[0]
    o = {'limit': 20, 'out': ''}
    rest = args[1:]
    i = 0
    while i < len(rest):
        x = rest[i]
        if x.startswith('--'):
            k = x[2:]
            if '=' in k:
                k, _, v = k.partition('=')
            elif i + 1 < len(rest):
                i += 1
                v = rest[i]
            else:
                v = ''
            if k in o:
                o[k] = int(v) if k == 'limit' else v
        i += 1
    same = []
    diff = []
    nosig = 0
    n = 0
    for line in open(path, encoding='utf-8'):
        p = line.rstrip('\n').split('\t')
        if len(p) < 5:
            continue
        n += 1
        astr, bstr = p[0], p[1]
        sa_, sb_ = sig_of(astr), sig_of(bstr)
        if not sa_ and not sb_:
            nosig += 1
            continue
        if sa_ == sb_:
            same.append(line.rstrip('\n'))
        else:
            diff.append(line.rstrip('\n'))
    print('rows=%d no_sig=%d sig_same=%d sig_diff=%d' % (n, nosig, len(same), len(diff)))
    print('\n-- same --')
    for x in same[:o['limit']]:
        p = x.split('\t')
        print('  %-36s | %-36s' % (p[0][:34], p[1][:34]))
    print('\n-- diff --')
    for x in diff[:10]:
        p = x.split('\t')
        print('  %-36s | %-36s' % (p[0][:34], p[1][:34]))
    if o['out']:
        open(o['out'], 'w', encoding='utf-8').write('\n'.join(same))
        print('out|%s|%d' % (o['out'], len(same)))
    return 0


def cmd_hanfilter(args):
    path = args[0]
    o = {'limit': 30, 'out': '', 'minover': 1, 'minsig': 1}
    rest = args[1:]
    i = 0
    while i < len(rest):
        x = rest[i]
        if x.startswith('--'):
            k = x[2:]
            if '=' in k:
                k, _, v = k.partition('=')
            elif i + 1 < len(rest):
                i += 1
                v = rest[i]
            else:
                v = ''
            if k in o:
                o[k] = v if k == 'out' else int(v)
        i += 1
    keep = []
    rej = {'sig_diff': 0, 'no_sig': 0, 'no_han_overlap': 0}
    n = 0
    for line in open(path, encoding='utf-8'):
        p = line.rstrip('\n').split('\t')
        if len(p) < 5:
            continue
        n += 1
        astr, bstr = p[0], p[1]
        sa_, sb_ = sig_of(astr), sig_of(bstr)
        if not sa_ and not sb_:
            rej['no_sig'] += 1
            continue
        if sa_ != sb_ or len(sa_) < o['minsig']:
            rej['sig_diff'] += 1
            continue
        ov = len(han_set(astr) & han_set(bstr))
        if ov < o['minover']:
            rej['no_han_overlap'] += 1
            continue
        keep.append((line.rstrip('\n'), ov))
    print('rows=%d keep=%d rej=%s' % (n, len(keep), rej))
    for x, ov in keep[:o['limit']]:
        p = x.split('\t')
        print('  ov=%-2d %-34s | %-34s' % (ov, p[0][:32], p[1][:32]))
    if o['out']:
        open(o['out'], 'w', encoding='utf-8').write('\n'.join(x for x, ov in keep))
        print('out|%s|%d' % (o['out'], len(keep)))
    return 0


def cmd_psample(args):
    path = args[0]
    o = {'n': 20}
    rest = args[1:]
    i = 0
    while i < len(rest):
        x = rest[i]
        if x.startswith('--'):
            k = x[2:]
            if '=' in k:
                k, _, v = k.partition('=')
            elif i + 1 < len(rest):
                i += 1
                v = rest[i]
            else:
                v = ''
            if k in o:
                o[k] = int(v)
        i += 1
    lines = [l.rstrip('\n') for l in open(path, encoding='utf-8') if l.strip()]
    n = len(lines)
    step = max(1, n // o['n'])
    print('lines=%d step=%d' % (n, step))
    k = 0
    shown = 0
    while k < n and shown < o['n']:
        p = lines[k].split('\t')
        print('#%-3d %-42s | %-42s r=%s' % (k, p[0][:40].replace('\n', ' '), p[1][:40].replace('\n', ' '), p[4] if len(p) > 4 else '-'))
        shown += 1
        k += step
    return 0


def cmd_mkpairs(args):
    src, out = args[0], args[1]
    seen = set()
    lines = []
    skip = {'dup': 0, 'has_kakko': 0, 'bad': 0}
    for line in open(src, encoding='utf-8'):
        p = line.rstrip('\n').split('\t')
        if len(p) < 2:
            skip['bad'] += 1
            continue
        a, b = p[0], p[1]
        if not a or not b:
            skip['bad'] += 1
            continue
        if '\t' in a or '\t' in b or '\n' in b:
            skip['bad'] += 1
            continue
        if '（' in a or '（' in b:
            skip['has_kakko'] += 1
            continue
        if a in seen:
            skip['dup'] += 1
            continue
        seen.add(a)
        lines.append('%s\t%s' % (a, b))
    open(out, 'w', encoding='utf-8').write('\n'.join(lines))
    print('pairs=%d skip=%s out=%s' % (len(lines), skip, out))
    return 0


ELEM_JP = {'火': '火', '水': '水', '木': '木', '雷': '雷', '地': '地', '風': '风', '光': '光', '闇': '暗', '無': '无'}
ELEM_CN = set('火水木雷地风光暗无')


def elems_jp(s):
    return set(ELEM_JP[c] for c in s if c in ELEM_JP)


def elems_cn(s):
    return set(c for c in s if c in ELEM_CN)


def cmd_elemfilter(args):
    path = args[0]
    o = {'limit': 30, 'out': ''}
    rest = args[1:]
    i = 0
    while i < len(rest):
        x = rest[i]
        if x.startswith('--'):
            k = x[2:]
            if '=' in k:
                k, _, v = k.partition('=')
            elif i + 1 < len(rest):
                i += 1
                v = rest[i]
            else:
                v = ''
            if k in o:
                o[k] = v if k == 'out' else int(v)
        i += 1
    keep = []
    rej = {'elem_mismatch': 0}
    n = 0
    for line in open(path, encoding='utf-8'):
        p = line.rstrip('\n').split('\t')
        if len(p) < 2:
            continue
        n += 1
        astr, bstr = p[0], p[1]
        ea, eb = elems_jp(astr), elems_cn(bstr)
        if ea and ea != eb:
            rej['elem_mismatch'] += 1
            continue
        keep.append(line.rstrip('\n'))
    print('rows=%d keep=%d rej=%s' % (n, len(keep), rej))
    for x in keep[:o['limit']]:
        p = x.split('\t')
        print('  %-40s | %-40s' % (p[0][:38].replace('\n', ' '), p[1][:38].replace('\n', ' ')))
    if o['out']:
        open(o['out'], 'w', encoding='utf-8').write('\n'.join(keep))
        print('out|%s|%d' % (o['out'], len(keep)))
    return 0


def main():
    a = sys.argv[1:]
    if not a:
        print(__doc__)
        return 2
    if a[0] == 'probe':
        for p in a[1:]:
            probe(p)
        return 0
    if a[0] == 'elemfilter':
        return cmd_elemfilter(a[1:])
    if a[0] == 'mkpairs':
        return cmd_mkpairs(a[1:])
    if a[0] == 'psample':
        return cmd_psample(a[1:])
    if a[0] == 'hanfilter':
        return cmd_hanfilter(a[1:])
    if a[0] == 'verifysig':
        return cmd_verifysig(a[1:])
    if a[0] == 'segstat':
        return cmd_segstat(a[1:])
    if a[0] == 'interp':
        return cmd_interp(a[1:])
    if a[0] == 'mono':
        return cmd_mono(a[1:])
    if a[0] == 'sig':
        return cmd_sig(a[1:])
    if a[0] == 'kht':
        return cmd_kht(a[1:])
    if a[0] == 'bstat':
        return cmd_bstat(a[1:])
    if a[0] == 'match':
        return cmd_match(a[1:])
    if a[0] == 'anchors_at':
        return cmd_anchors_at(a[1:])
    if a[0] == 'diag':
        return cmd_diag(a[1:])
    if a[0] == 'cjk':
        return cmd_cjk(a[1:])
    if a[0] == 'anchor':
        return cmd_anchor(a[1:])
    if a[0] == 'findstr':
        return cmd_findstr(a[1:])
    if a[0] == 'dump':
        return cmd_dump(a[1:])
    if a[0] == 'findtable':
        return cmd_findtable(a[1:])
    if a[0] == 'list':
        return cmd_list(a[1:])
    if a[0] == 'pair':
        return cmd_pair(a[1:])
    if a[0] == 'stats':
        return cmd_stats(a[1:])
    print('unknown: %s' % a[0])
    return 2


if __name__ == '__main__':
    sys.exit(main())
