"""把「审计 + 人评错配清单」变成三份可执行清单（只读输入，只写清单）。

用法：
  py-run i18n_pairs_plan.py --pairs <_pairs_clean.txt> --audit <_audit.tsv> --wrong <_pairs_rollback_ids.txt> \
        --outdir <abs 目录>

产出：
  _pairs_rollback.txt      错且在容器里 → 交给 i18n_vstring_unappend.py --pairs
  _pairs_wrong_pending.txt 错且未落地 → 记录（不再补）
  _i18n_append_batch5.txt  未落地且未被判错 → 交给 i18n_vstring_append.py --pairs

判据：id 与 _pairs_clean.txt 行号一致（0 基）；landed_keys 取自审计 TSV。
"""
import os
import sys

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass


def main():
    a = sys.argv[1:]
    pairs_p = a[a.index('--pairs') + 1]
    audit_p = a[a.index('--audit') + 1]
    wrong_p = a[a.index('--wrong') + 1]
    outdir = a[a.index('--outdir') + 1]

    rows = []
    for line in open(pairs_p, encoding='utf-8'):
        if not line.strip():
            continue
        p = line.rstrip('\n').split('\t')
        if len(p) < 2 or not p[0] or not p[1]:
            continue
        rows.append((p[0], p[1]))
    audit = {}
    hdr = None
    for line in open(audit_p, encoding='utf-8'):
        if not line.strip():
            continue
        p = line.rstrip('\n').split('\t')
        if hdr is None:
            hdr = p
            continue
        d = dict(zip(hdr, p))
        audit[int(d['id'])] = int(d['landed_keys'])

    wrong = set()
    for line in open(wrong_p, encoding='utf-8'):
        s = line.strip().split('\t')[0]
        if not s or s.startswith('#'):
            continue
        try:
            wrong.add(int(s))
        except ValueError:
            pass

    seen = {}
    roll, wrongp, batch = [], [], []
    dup = 0
    for i, (jp, zh) in enumerate(rows):
        if jp in seen:
            dup += 1
            continue
        seen[jp] = i
        lk = audit.get(i, 0)
        if i in wrong:
            (roll if lk > 0 else wrongp).append((jp, zh))
        elif lk == 0:
            batch.append((jp, zh))

    os.makedirs(outdir, exist_ok=True)
    for name, lst in (('_pairs_rollback.txt', roll), ('_pairs_wrong_pending.txt', wrongp),
                      ('_i18n_append_batch5.txt', batch)):
        path = os.path.join(outdir, name)
        open(path, 'w', encoding='utf-8').write('\n'.join('%s\t%s' % (j, z) for j, z in lst))
        print('%s|%d' % (name, len(lst)))
    print('rows=%d dup_jp=%d wrong=%d' % (len(rows), dup, len(wrong)))
    missing = sorted(wrong - set(range(len(rows))))
    if missing:
        print('WRONG_ID_OUT_OF_RANGE|%s' % missing)
    return 0


if __name__ == '__main__':
    sys.exit(main())
