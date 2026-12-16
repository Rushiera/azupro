"""路 B 侦察：64 位 text id = (row<<32)|field 的高位落在哪张表（只读）。

用法：
  py-run workspace:azupro/raw/azupro/tools/i18n_textid_probe.py <tables目录> <源表> <列名> [out.txt]
"""
import json
import os
import sys
from collections import Counter, defaultdict

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass


def load_ids(tdir):
    """{表名: set(id)} —— 只取 id 列"""
    out = {}
    for fn in os.listdir(tdir):
        if not fn.endswith('.json'):
            continue
        t = fn[:-5]
        try:
            with open(os.path.join(tdir, fn), 'r', encoding='utf-8') as f:
                data = json.load(f)
        except Exception:  # noqa: BLE001
            continue
        if not isinstance(data, list):
            continue
        ids = set()
        for r in data:
            if isinstance(r, dict) and isinstance(r.get('id'), int):
                ids.add(r['id'])
        out[t] = ids
    return out


def main():
    a = sys.argv[1:]
    root, table, col = a[0], a[1], a[2]
    out = a[3] if len(a) > 3 else r'D:\Mau\WorkSpace\tools\CatTemp\textid_probe.txt'
    tdir = os.path.join(root, 'Tables')
    with open(os.path.join(tdir, table + '.json'), 'r', encoding='utf-8') as f:
        src = json.load(f)
    ids = load_ids(tdir)
    print('tables=%d' % len(ids))
    # 源表的 row 与 field
    rows = []
    for r in src:
        v = r.get(col)
        if not isinstance(v, str):
            continue
        try:
            v = int(v)
        except ValueError:
            continue
        hi = v >> 32
        lo = v & 0xFFFFFFFF
        rows.append((r.get('id'), v, hi, lo))
    print('rows_with_%s=%d' % (col, len(rows)))
    print('hi32 sample=%s' % [x[2] for x in rows[:10]])
    print('lo32 set=%s' % sorted({x[3] for x in rows})[:20])
    hit = Counter()
    hit_detail = defaultdict(list)
    for rid, v, hi, lo in rows:
        for t, s in ids.items():
            if hi in s:
                hit[t] += 1
                if len(hit_detail[t]) < 5:
                    hit_detail[t].append((rid, hi, lo))
    print('hi32 命中表: %s' % (hit.most_common(10),))
    for t, n in hit.most_common(5):
        print('  [%s] n=%d sample=%s' % (t, n, hit_detail[t]))
    with open(out, 'w', encoding='utf-8', newline='\n') as f:
        for t, n in hit.most_common():
            f.write('%s\t%d\t%s\n' % (t, n, hit_detail[t]))
        f.write('---\n')
        for rid, v, hi, lo in rows[:50]:
            f.write('%s\t%d\t%d\t%d\n' % (rid, v, hi, lo))
    print('out=%s' % out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
