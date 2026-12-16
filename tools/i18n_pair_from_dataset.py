"""用 3217420 数据集（官方中文）给 3075915 池子自动配对：日文 -> 中文。

原理：
  客户端表行（MMap）里 string 列 = VString key（4 B）→ 池 offset 表 → 日文串
  数据集 `tables/Tables/<表>.json` 同一 `id` 行的同名列 = 官方中文
  ⇒ 同一 (表, id, 列名) 二元组直接配对，不需要人工翻译。

用法：
  py-run workspace:azupro/raw/azupro/tools/i18n_pair_from_dataset.py [--tables a,b,c] [--out <tsv>] [--max-per-jp 1]
输出：tsv 每行 `日文<TAB>中文`（去重；同一日文多个中文时取出现次数最多者）；stdout 给每表计数与样例。
"""
import json
import os
import sys

RUN = r'D:\Mau\WorkSpace\azupro\raw\azupro\run'
TOOLS = r'D:\Mau\WorkSpace\azupro\raw\azupro\tools'
TABLES = r'D:\Mau\WorkSpace\azupro\raw\azupro\tables\Tables'
sys.path.insert(0, RUN)
sys.path.insert(0, TOOLS)

import k166_read_table as K  # noqa: E402
from i18n_vstring_patch import Pool, BASE, OFF_TABLE_FILE  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass


def has_kana(s):
    return any(0x3040 <= ord(c) <= 0x30FF or 0x31F0 <= ord(c) <= 0x31FF for c in s)


def has_han(s):
    return any(0x3400 <= ord(c) <= 0x9FFF or 0xF900 <= ord(c) <= 0xFAFF for c in s)


def main():
    args = sys.argv[1:]
    only = None
    out = os.path.join(TOOLS, '_pairs_dataset.tsv')
    for a in args:
        if a.startswith('--tables='):
            only = set(a.split('=', 1)[1].split(','))
        elif a.startswith('--out='):
            out = a.split('=', 1)[1]
    dec, entries = K.load()
    pool = Pool()
    tbl_base = OFF_TABLE_FILE - BASE
    plain = pool.plain
    n_plain = len(plain)

    def resolve(key):
        p = tbl_base + key * 4
        if p + 4 > n_plain:
            return None
        off = int.from_bytes(plain[p:p + 4], 'little')
        rel = off - BASE
        if rel < 0 or rel + 4 >= n_plain:
            return None
        ln = int.from_bytes(plain[rel:rel + 4], 'little')
        if ln == 0 or ln > 20000 or rel + 4 + ln > n_plain:
            return None
        try:
            return plain[rel + 4:rel + 4 + ln].decode('utf-8')
        except UnicodeDecodeError:
            return None

    pairs = {}
    stat = []
    names = sorted(entries)
    if only:
        names = [x for x in names if x in only]
    for name in names:
        p = os.path.join(TABLES, name + '.json')
        if not os.path.exists(p):
            continue
        try:
            ds = json.load(open(p, encoding='utf-8'))
        except Exception:
            continue
        if not isinstance(ds, list):
            continue
        byid = {}
        for row in ds:
            if isinstance(row, dict) and 'id' in row:
                byid[row['id']] = row
        if not byid:
            continue
        try:
            t = K.Table(dec, entries[name], name)
        except Exception:
            continue
        if not t.ok:
            continue
        got = 0
        try:
            keys = t.keys()
        except Exception:
            continue
        for r in range(t.rows):
            rid = keys[r]
            drow = byid.get(rid)
            if drow is None:
                drow = byid.get(str(rid))
            if drow is None:
                continue
            try:
                vals = t.raw_row(r)
            except Exception:
                continue
            for c, v in enumerate(vals):
                if c >= len(t.types) or t.types[c] != 'string':
                    continue
                if c >= len(t.names):
                    continue
                col = t.names[c]
                zh = drow.get(col)
                if not isinstance(zh, str) or not zh or not has_han(zh):
                    continue
                jp = resolve(v)
                if not jp or not has_kana(jp) or jp == zh:
                    continue
                if '（' in jp:
                    continue
                pairs.setdefault(jp, {})
                pairs[jp][zh] = pairs[jp].get(zh, 0) + 1
                got += 1
        if got:
            stat.append((name, got))
    stat.sort(key=lambda x: -x[1])
    print('tables_with_pairs=%d pairs_raw=%d unique_jp=%d'
          % (len(stat), sum(x[1] for x in stat), len(pairs)))
    for name, got in stat[:25]:
        print('  %-28s %6d' % (name, got))
    lines = []
    multi = 0
    for jp, zhmap in pairs.items():
        if len(zhmap) > 1:
            multi += 1
        zh = max(zhmap.items(), key=lambda kv: kv[1])[0]
        if '\t' in jp or '\n' in jp or '\t' in zh or '\n' in zh:
            continue
        lines.append('%s\t%s' % (jp, zh))
    lines.sort()
    with open(out, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    print('out=%s lines=%d multi_zh_jp=%d' % (out, len(lines), multi))
    for line in lines[:15]:
        print('  ' + line)
    return 0


if __name__ == '__main__':
    sys.exit(main())
