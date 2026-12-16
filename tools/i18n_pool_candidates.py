# -*- coding: utf-8 -*-
"""i18n_pool_candidates —— 把热表（`run/i18n_live.json`）逐条判「能不能落到池里」。

为什么需要：live 层是内存态，UI 重建就掉（任务列表 / 追踪栏已实测反复掉）。
能落的落池 → 客户端下次启动自己读中文；落不下的再想静态面（assets `ja` / static 包）。

做法：一次遍历池的 offset 表，取「串 == 热表某个 key」的全部命中；命中即写进 pairs 文件
（`日文<TAB>中文`；中文从热表值里剥掉 `（日文）` 后缀），供 `i18n_vstring_append.py` 用。

用法：
  py-run workspace:azupro/raw/azupro/tools/i18n_pool_candidates.py [--json <热表>] [--out <pairs>]
判据：`IN_POOL=n / NOT_IN_POOL=m / total=k`；pairs 行数 == IN_POOL。
"""
import json
import sys

sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\raw\azupro\tools')

from i18n_vstring_unappend import VPool, CUR  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

TABLE = r'D:\Mau\WorkSpace\azupro\raw\azupro\run\i18n_live.json'
OUT = r'D:\Mau\WorkSpace\azupro\raw\azupro\tools\_pairs_pool_persist.txt'


def zh_of(jp, val):
    """热表值 `中文（日文）` → 中文；顺带剥掉颜色标签与计数（那是客户端运行时拼的，不该进池）。

    例：`任意の…<color=#eea270> (0/1)</color>` 的中文部分是 `完成任意坐骑试炼 1 次<color=…#eea270> (0/1)</color>`
        → 取 `<color=` 之前那段，因为池里只有基串。
    """
    v = val
    for cand in (jp, jp.rstrip(), jp.strip()):
        suf = '（' + cand + '）'
        if v.endswith(suf):
            v = v[:-len(suf)]
            break
    i = v.find('<color=')
    if i >= 0:
        v = v[:i]
    return v.strip()


def derived(jp):
    """带颜色标签/进度的串，池里存的是**去掉标签与计数的那段**（客户端运行时拼）。

    例：`任意の…クリアする<color=#eea270> (1/1)</color>` → 池里可能是 `任意の…クリアする`。
    """
    out = []
    base = jp.split('<color=')[0].strip()
    if base and base != jp:
        out.append(base)
    # 再去掉结尾的 (0/1) / (1/1) 这类计数
    b2 = base
    i = b2.rfind('(')
    if i > 0 and b2.endswith(')'):
        tail = b2[i + 1:-1]
        if tail and all(c.isdigit() or c == '/' for c in tail):
            b2 = b2[:i].strip()
    if b2 and b2 not in out and b2 != jp:
        out.append(b2)
    return out


def main():
    argv = sys.argv[1:]
    table_path = argv[argv.index('--json') + 1] if '--json' in argv else TABLE
    out_path = argv[argv.index('--out') + 1] if '--out' in argv else OUT
    table = json.load(open(table_path, encoding='utf-8'))
    print('table=%d|%s' % (len(table), table_path))
    pool = VPool(CUR)
    print('pool|size=%d|keys=%d' % (pool.size, pool.geom()[2]))
    found = {}
    for key, off, text in pool.iter_strings():
        if text in table and text not in found:
            found[text] = key
    # 第二遍：带 <color=…> / (n/m) 的串，按「去标签基串」再找一次（先建 needle 字典，避免 O(N×M)）
    needle = {}
    for jp in table:
        if jp in found:
            continue
        for b in derived(jp):
            needle.setdefault(b, jp)
    found_base = {}
    for key, off, text in pool.iter_strings():
        jp = needle.get(text)
        if jp and text not in found_base:
            found_base[text] = (key, jp)
    lines = []
    for jp in table:
        if jp in found:
            lines.append('%s\t%s' % (jp, zh_of(jp, table[jp])))
    for b, (key, jp) in found_base.items():
        lines.append('%s\t%s' % (b, zh_of(jp, table[jp])))
    open(out_path, 'w', encoding='utf-8').write('\n'.join(lines) + ('\n' if lines else ''))
    print('IN_POOL=%d|IN_POOL_BASE=%d|NOT_IN_POOL=%d|total=%d|pairs=%s'
          % (len(found), len(found_base),
             len(table) - len(found) - len({jp for _b, (_k, jp) in found_base.items()}),
             len(table), out_path))
    for jp in table:
        if jp in found:
            print('  IN   key=%-8d %r' % (found[jp], jp[:44]))
    for b, (key, jp) in found_base.items():
        print('  BASE key=%-8d %r  (for %r)' % (key, b[:40], jp[:24]))
    for jp in table:
        if jp in found:
            continue
        if any(jp == j for _b, (_k, j) in found_base.items()):
            continue
        print('  OUT  %r' % jp[:60])
    return 0


if __name__ == '__main__':
    sys.exit(main())
