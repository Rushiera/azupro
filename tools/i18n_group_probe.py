"""组锚侦察：池 key 区间 dump / 数据集表结构探针（只读，不写客户端）。

用法：
  py-run workspace:azupro/raw/azupro/tools/i18n_group_probe.py pool <池> <k0> <k1> [out.tsv]
  py-run workspace:azupro/raw/azupro/tools/i18n_group_probe.py ds <tables目录> <表名> [字段,字段] [out.txt]
"""
import json
import os
import sys

sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\raw\azupro\tools')
from i18n_vstring_unappend import VPool  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass


def dump_pool(path, k0, k1, out):
    p = VPool(path)
    lines = []
    n = 0
    for key, off, s in p.iter_strings():
        if key < k0:
            continue
        if key > k1:
            break
        n += 1
        lines.append('%d\t%d\t%d\t%s' % (key, off, len(s.encode('utf-8')), s.replace('\t', ' ')))
    print('pool_keys=%d range=[%d,%d]' % (n, k0, k1))
    if out:
        with open(out, 'w', encoding='utf-8', newline='\n') as f:
            f.write('\n'.join(lines) + '\n')
        print('out=%s bytes=%d' % (out, os.path.getsize(out)))
    else:
        for ln in lines[:400]:
            print(ln)
    return 0


def probe_ds(root, table, fields, out):
    path = os.path.join(root, 'Tables', table + '.json')
    with open(path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    print('table=%s rows=%d type=%s' % (table, len(data), type(data).__name__))
    if isinstance(data, dict):
        print('top_keys=%s' % list(data.keys())[:20])
        return 0
    keys = sorted({k for r in data[:200] for k in (r.keys() if isinstance(r, dict) else [])})
    print('fields=%s' % keys)
    fl = [x for x in fields.split(',') if x] if fields else []
    lines = []
    for r in data:
        if not isinstance(r, dict):
            continue
        row = [str(r.get('id', ''))]
        for f in fl:
            v = r.get(f)
            row.append('%s=%r' % (f, v))
        lines.append('\t'.join(row))
    print('emitted=%d' % len(lines))
    tgt = out or os.path.join(r'D:\Mau\WorkSpace\tools\CatTemp', 'ds_probe_%s.tsv' % table)
    with open(tgt, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    print('out=%s bytes=%d' % (tgt, os.path.getsize(tgt)))
    for ln in lines[:8]:
        print(ln)
    return 0


def main():
    a = sys.argv[1:]
    if not a:
        print(__doc__)
        return 2
    mode = a[0]
    if mode == 'pool':
        return dump_pool(a[1], int(a[2]), int(a[3]), a[4] if len(a) > 4 else None)
    if mode == 'ds':
        return probe_ds(a[1], a[2], a[3] if len(a) > 3 else '', a[4] if len(a) > 4 else None)
    print('unknown mode=%s' % mode)
    return 2


if __name__ == '__main__':
    sys.exit(main())
