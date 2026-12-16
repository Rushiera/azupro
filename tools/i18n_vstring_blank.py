# -*- coding: utf-8 -*-
"""vstring 池「置空」工具：把某条屏上文本换成**一个空格**（达到不显示的效果）。

背景：
  屏幕上一行字 = 池里一条串（`key -> offset 表项 -> [u32 len][UTF-8]`）。
  槽位定长，直接改短不安全（会造成跨 4 KB 块相位错），所以沿用**追加 + 回指**：
    ① 把新串（默认一个空格）追加到 content 末尾（不覆盖任何原串）；
    ② 把引用该串的 offset 表项改指新位置；
    ③ 追加落位前检查不跨 4 KB 块（§17 教训：跨块写 = 客户端读到垃圾）；
    ④ 写前整文件快照，写后逐 key 重读 == 期望。
  追加会涨文件长度 → 之后必须跑 `i18n_vstring_header_fix.py --apply`（头不会自动涨）。

用法：
  py-run workspace:azupro/raw/azupro/tools/i18n_vstring_blank.py --scan  <needle文件>          # 只读：命中串 + key
  py-run workspace:azupro/raw/azupro/tools/i18n_vstring_blank.py --text  <文件>                # dry：计划置空的 key
  py-run workspace:azupro/raw/azupro/tools/i18n_vstring_blank.py --text  <文件> --apply        # 写（游戏在跑即拒）
  --keep <n>        追加内容（默认 1 个空格）；`--keep 0` = 空串（长度 0 的串客户端可能视为无）
  --by-key 123,456  直接按 key 置空（不走文本匹配）

判据：每条命中 key 重读 == 空格；差异只落 offset 表 + 尾部追加区；文件长度 = 原长 + 追加量。
"""
import os
import shutil
import struct
import subprocess
import sys
import time

sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\raw\azupro\tools')
from i18n_vstring_unappend import VPool, CUR, SNAP_DIR, game_running  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

BASE = 4120
BLK = 4096


def read_needles(path):
    text = open(path, encoding='utf-8').read()
    return [ln for ln in text.split('\n') if ln.strip()]


def read_pairs(path):
    out = []
    for line in open(path, encoding='utf-8'):
        if not line.strip():
            continue
        p = line.rstrip('\n').split('\t')
        if len(p) >= 2 and p[0] and p[1]:
            # pairs 文件用 `\n` 转义换行（一行一对）——落池前还原成真换行
            jp = p[0].replace('\\n', '\n')
            zh = p[1].replace('\\n', '\n')
            out.append((jp, zh))
    return out


def plan_pairs(pool, pairs, form):
    """按 `form` 造新串并定位：返回 [(key, off, old, new)]。

    form：
      `zh-jp`  → `中文（日文）`（2026-12-10 起主理人要的形态）
      `jp-zh`  → `日文（中文）`（旧形态）
    """
    want = {}
    for jp, zh in pairs:
        want[jp] = zh
    plan = []
    seen = set()
    for key, off, text in pool.iter_strings():
        zh = want.get(text)
        if zh is None:
            continue
        new = (zh + '（' + text + '）') if form == 'zh-jp' else (text + '（' + zh + '）')
        plan.append((key, off, text, new))
        seen.add(text)
    return plan, seen


def main():
    args = sys.argv[1:]
    apply = '--apply' in args
    keep = ' '
    if '--keep' in args:
        keep = args[args.index('--keep') + 1]
    pool = VPool(CUR)
    obase, _, nkeys = pool.geom()
    print('pool|size=%d|keys=%d' % (pool.size, nkeys))
    jobs = []          # [(key, body_bytes, expect_text)]
    if '--scan' in args:
        needles = read_needles(args[args.index('--scan') + 1])
        want = set(needles)
        hits = []
        for key, off, text in pool.iter_strings():
            if text in want:
                hits.append((key, off, text))
                print('  HIT key=%d file=%d len=%d %r' % (key, off, len(text.encode('utf-8')), text[:60]))
        print('scan_hits=%d' % len(hits))
        return 0
    if '--pairs' in args:
        pairs = read_pairs(args[args.index('--pairs') + 1])
        form = 'zh-jp'
        if '--form' in args:
            form = args[args.index('--form') + 1]
        plan, seen = plan_pairs(pool, pairs, form)
        miss = [jp for jp, _zh in pairs if jp not in seen]
        for key, off, old, new in plan[:200]:
            print('  PAIR key=%-8d %r -> %r' % (key, old[:32], new[:48]))
        print('pairs=%d|matched=%d|missing=%d|form=%s' % (len(pairs), len(plan), len(miss), form))
        for jp in miss[:20]:
            print('  MISS %r' % jp[:44])
        if not plan:
            print('plan=0|NOTHING_TO_DO')
            return 1
        for key, off, old, new in plan:
            jobs.append((key, new.encode('utf-8'), new))
    else:
        if '--by-key' in args:
            keys = {int(x) for x in args[args.index('--by-key') + 1].split(',') if x.strip()}
            for key, off, text in pool.iter_strings():
                if key in keys:
                    jobs.append((key, keep.encode('utf-8'), keep))
                    print('  KEY key=%d file=%d %r' % (key, off, text[:60]))
        elif '--text' in args:
            needles = read_needles(args[args.index('--text') + 1])
            want = set(needles)
            for key, off, text in pool.iter_strings():
                if text in want:
                    jobs.append((key, keep.encode('utf-8'), keep))
                    print('  HIT key=%d file=%d len=%d %r' % (key, off, len(text.encode('utf-8')), text[:60]))
        else:
            print(__doc__)
            return 2
        if not jobs:
            print('plan=0|NOTHING_TO_DO')
            return 1
        print('plan=%d|keep=%r|keep_bytes=%d' % (len(jobs), keep, len(keep.encode('utf-8'))))
    if not apply:
        print('DRY-RUN|no_write')
        return 0
    if game_running():
        print('REFUSED|game_running')
        return 2
    os.makedirs(SNAP_DIR, exist_ok=True)
    snap = os.path.join(SNAP_DIR, 'cur_%s.r' % time.strftime('%Y%m%d_%H%M%S'))
    shutil.copy2(CUR, snap)
    print('snapshot|%s' % snap)
    expect = {}
    added = 0
    pads = 0
    for key, body, want_text in jobs:
        pos = BASE + len(pool.plain)
        if (pos % BLK) + 4 + len(body) > BLK:
            pad = BLK - (pos % BLK)
            pool.plain += b'\x00' * pad
            pos += pad
            pads += pad
        new_off = pos
        pool.plain += struct.pack('<I', len(body)) + body
        added += 4 + len(body)
        struct.pack_into('<I', pool.plain, obase + key * 4, new_off)
        expect[key] = want_text
    pool.write_back()
    fresh = VPool(CUR)
    ok = 0
    for key, want_text in expect.items():
        got = fresh.read_key(key)
        if got == want_text:
            ok += 1
        else:
            print('  VERIFY_FAIL key=%d got=%r want=%r' % (key, (got or '')[:32], want_text[:32]))
    print('DONE|ok=%d/%d|added=%d|pad=%d|file_len=%d'
          % (ok, len(expect), added, pads, os.path.getsize(CUR)))
    return 0 if ok == len(expect) else 1


if __name__ == '__main__':
    sys.exit(main())
