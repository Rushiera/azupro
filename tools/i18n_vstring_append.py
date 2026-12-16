"""vstring 池「追加式」中文化（日文（中文），共用一行）——回指法。

原理（D/12 §三十五）：
  读路径 = key -> offset 表项（文件 30,451,668 + key*4，表项 = 文件绝对偏移）
           -> [u32 len][len B UTF-8] @ 偏移
  槽位长度固定：把「日文（中文）」塞回原槽位必然变长 → 原槽位放不下。
  做法：把新串追加到 content 末尾（不覆盖任何原串），再把引用该原串的 offset 表项
        改为指向新位置。原串保持原样（其它引用者不受影响）。

用法：
  --header                            打印头部魔法值所在位置（诊断）
  --pairs <pairs文件> [--apply] [--grow-header]
      pairs 每行 `日文<TAB>中文`（精确整串匹配；中文进全角括号追加在日文后）
  --dump-tail                         打印 content 尾部 512 B 的 u32（诊断）

判据：命中 1 条 · 表项改后 = 新偏移 · 重读 == 日文（中文） · 原偏移原串不变。
"""
import os
import struct
import subprocess
import sys

sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\raw\azupro\tools')
from i18n_vstring_patch import Pool, BASE, LOCAL, OFF_TABLE_FILE  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

MAGIC = {
    'vstringwr_totalBytes': 99091261,
    'hashwr_totalBytes': 30451624,
    'vstringwr_startPosition': 30451648,
    'offsetStartPosition': 30451668,
    'stringsStartPosition': 37000272,
    'stringsCount': 1631807,
    'bucketsCount': 1674319,
    'hashStartPosition': 6701420,
}


def game_running():
    try:
        out = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq AzurPromiliaJP.exe'],
                             capture_output=True, text=True, timeout=15)
        return 'AzurPromiliaJP.exe' in (out.stdout or '')
    except Exception:
        return False


def find_magic(pool):
    plain = pool.plain
    for name, val in MAGIC.items():
        pat = struct.pack('<I', val)
        pos = []
        start = 0
        while True:
            i = plain.find(pat, start)
            if i < 0:
                break
            pos.append(i)
            start = i + 1
            if len(pos) >= 6:
                break
        print('%-24s %-12d file=%s' % (name, val, [BASE + p for p in pos]))


_IDX = None


def keys_for(pool, off):
    """off -> 引用它的 key 列表（首次调用建全表索引，之后 O(1)）。"""
    global _IDX
    if _IDX is None:
        _IDX = {}
        base = OFF_TABLE_FILE - BASE
        n = len(pool.plain)
        k = 0
        while base + (k + 1) * 4 <= n and k <= 1700000:
            v = struct.unpack_from('<I', pool.plain, base + k * 4)[0]
            if v:
                _IDX.setdefault(v, []).append(k)
            k += 1
    return _IDX.get(off, [])


def main():
    args = sys.argv[1:]
    pool = Pool()
    quiet = '--quiet' in args
    if '--header' in args:
        find_magic(pool)
        print('content_len=%d file_len=%d' % (len(pool.plain), os.path.getsize(LOCAL)))
        return 0
    if '--dump-tail' in args:
        n = len(pool.plain)
        for i in range(n - 64, n, 4):
            if i < 0:
                continue
            print('%d %d' % (BASE + i, struct.unpack_from('<I', pool.plain, i)[0]))
        return 0
    if '--pairs' not in args:
        print('usage: --header | --dump-tail | --pairs <file> [--apply] [--grow-header]')
        return 2
    p = args[args.index('--pairs') + 1]
    pairs = []
    for line in open(p, encoding='utf-8').read().split('\n'):
        if not line.strip():
            continue
        old, _, new = line.partition('\t')
        if old and new:
            pairs.append((old, new))
    # 建 old -> offsets
    hits = {o: [] for o, _ in pairs}
    for off, ln, b in pool.iter_strings():
        try:
            s = b.decode('utf-8')
        except UnicodeDecodeError:
            continue
        if s in hits:
            hits[s].append(off)
    plan = []
    skipped_paren = 0
    for old, new in pairs:
        offs = hits[old]
        if '（' in old:
            skipped_paren += 1
            if not quiet:
                print('\n-- %r  SKIP|already_paren' % old)
            continue
        disp = old + '（' + new + '）'
        if not quiet:
            print('\n-- %r -> %r  exact_hits=%d  new_bytes=%d'
                  % (old, disp, len(offs), len(disp.encode('utf-8'))))
            for off in offs[:4]:
                print('   file=%d' % off)
        if not offs:
            continue
        ks = []
        for o in offs:
            ks.extend(keys_for(pool, o))
        ks = sorted(set(ks))
        if not quiet:
            print('   keys=%d' % len(ks))
        if not ks:
            if not quiet:
                print('   SKIP|no_key')
            continue
        plan.append((olds if False else offs[0], old, new, ks))
    # #165：目标串若已在池里（同一句话已有「中文（日文）」形态），不再追加 —— 否则客户端报 repeat chinese
    target = {old + '（' + new + '）' for _, old, new, _ in plan}
    present = set()
    for off, ln, b in pool.iter_strings():
        try:
            s = b.decode('utf-8')
        except UnicodeDecodeError:
            continue
        if s in target:
            present.add(s)
    if present:
        before = len(plan)
        plan = [x for x in plan if (x[1] + '（' + x[2] + '）') not in present]
        if not quiet:
            for s in sorted(present)[:10]:
                print('   SKIP|disp_exists %r' % s)
            print('   disp_exists skipped=%d' % (before - len(plan)))
    if skipped_paren and not quiet:
        print('   already_paren skipped=%d' % skipped_paren)
    print('\nplan=%d' % len(plan))
    if '--apply' not in args:
        print('DRY-RUN|no_write')
        return 0
    if game_running():
        print('REFUSED|game_running')
        return 2
    if not plan:
        print('NOTHING_TO_DO')
        return 1
    added = 0
    for off, old, new, ks in plan:
        s = (old + '（' + new + '）').encode('utf-8')
        new_off = BASE + len(pool.plain)
        pool.plain += struct.pack('<I', len(s)) + s
        added += 4 + len(s)
        tbl = OFF_TABLE_FILE - BASE
        for k in ks:
            struct.pack_into('<I', pool.plain, tbl + k * 4, new_off)
        if not quiet:
            print('appended file=%d len=%d keys=%d -> %d' % (new_off, len(s), len(ks), off))
    if '--grow-header' in args:
        for name in ('vstringwr_totalBytes',):
            pat = struct.pack('<I', MAGIC[name])
            i = pool.plain.find(pat)
            if i >= 0:
                struct.pack_into('<I', pool.plain, i, MAGIC[name] + added)
                print('header_patch %s @file=%d %d -> %d'
                      % (name, BASE + i, MAGIC[name], MAGIC[name] + added))
    pool.write_back()
    fresh = Pool()
    ok = 0
    for off, old, new, ks in plan:
        want = old + '（' + new + '）'
        tbl = OFF_TABLE_FILE - BASE
        k = ks[0]
        o = struct.unpack_from('<I', fresh.plain, tbl + k * 4)[0]
        rel = o - BASE
        ln = struct.unpack_from('<I', fresh.plain, rel)[0]
        got = fresh.plain[rel + 4:rel + 4 + ln].decode('utf-8', 'replace')
        good = got == want
        ok += 1 if good else 0
        if not quiet:
            print('verify key=%d -> %r %s' % (k, got, 'OK' if good else 'MISMATCH'))
    print('DONE|%d/%d added=%d file_len=%d'
          % (ok, len(plan), added, os.path.getsize(LOCAL)))
    return 0 if ok == len(plan) else 1


if __name__ == '__main__':
    sys.exit(main())
