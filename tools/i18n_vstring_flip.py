# -*- coding: utf-8 -*-
"""vstring 池「追加式」形态反转：`日文（中文）` → `中文（日文）`（等长原地改写）。

为什么可以原地：反转只是把「前段 + 括号段 + 后段」换成「后段 + 括号段 + 前段」，
总字节数恒等（括号段与顺序无关），所以
  ① 槽位长度不变 → 不需要追加、不需要改 offset 表；
  ② 文件长度不变 → 头 `totalBytes` 不用校准（也不需要 header_fix）；
  ③ 写面只有一个字符串区间 → diff 只应落在 strings 区。

判据（比「形态猜测」强，因为用备份做无损对齐）：
  对同一 key：`bak` = 原文备份里的值，`cur` = 现役值。
  只有 `cur == bak + '（' + 中段 + '）'` 才算「追加式条目」——
  `bak` 做前缀锚点，**不可能把原文自带括号的串误反转**（那种串 cur == bak，直接跳过）。
  幂等：第二次跑时 cur 已是 `中文（日文）`，不再以 `bak + '（'` 开头 → 跳过。

用法：
  py-run i18n_vstring_flip.py                 # dry：只报告会反转多少条 + 前 20 例
  py-run i18n_vstring_flip.py --apply         # 写回（游戏在跑即拒；整文件快照先行）
  py-run i18n_vstring_flip.py --out X.jsonl   # 台账落点（默认 tools/_flip_ledger.jsonl）

边界：只碰「追加式条目」的字符串区间；不写 offset 表、不写 header、不碰 hash 段、不新增字节。
"""
import json
import os
import shutil
import struct
import subprocess
import sys
import time

sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\raw\azupro\tools')
from i18n_vstring_unappend import VPool, CUR, BAK, BASE, SNAP_DIR  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

OPEN = '（'
CLOSE = '）'
LEDGER = os.path.join(os.path.dirname(os.path.abspath(__file__)), '_flip_ledger.jsonl')


def game_running():
    try:
        out = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq AzurPromiliaJP.exe'],
                             capture_output=True, text=True, timeout=15)
        return 'AzurPromiliaJP.exe' in (out.stdout or '')
    except Exception:
        return False


def snap():
    """写前整文件快照（不可逆动作的前置）。"""
    os.makedirs(SNAP_DIR, exist_ok=True)
    dst = os.path.join(SNAP_DIR, 'cur_%s.r' % time.strftime('%Y%m%d-%H%M%S'))
    shutil.copy2(CUR, dst)
    return dst


def main():
    argv = sys.argv[1:]
    apply = '--apply' in argv
    out = LEDGER
    for i, a in enumerate(argv):
        if a == '--out' and i + 1 < len(argv):
            out = argv[i + 1]
    print('CUR=%s (%d B)' % (CUR, os.path.getsize(CUR)))
    print('BAK=%s (%d B)' % (BAK, os.path.getsize(BAK)))
    t0 = time.time()
    cur = VPool(CUR)
    bak = VPool(BAK)
    n = cur.geom()[2]
    print('stringsCount=%d  load=%.1fs' % (n, time.time() - t0))
    plan = []          # (key, off, old, new)
    seen_off = set()
    skipped_shared = 0
    for k in range(n):
        cs = cur.read_key(k)
        if cs is None:
            continue
        bs = bak.read_key(k)
        if bs is None or cs == bs:
            continue
        head = bs + OPEN
        if not cs.startswith(head) or not cs.endswith(CLOSE) or len(cs) <= len(head):
            continue
        mid = cs[len(head):-1]
        if not mid:
            continue
        new = mid + OPEN + bs + CLOSE
        if len(new.encode('utf-8')) != len(cs.encode('utf-8')):
            print('SKIP|len_mismatch|key=%d' % k)
            continue
        off = struct.unpack_from('<I', cur.plain, cur.geom()[0] + k * 4)[0]
        if off in seen_off:
            skipped_shared += 1
            continue
        seen_off.add(off)
        plan.append((k, off, cs, new))
    print('PLAN=%d  shared_off_skipped=%d  scan=%.1fs' % (len(plan), skipped_shared, time.time() - t0))
    for k, off, old, new in plan[:20]:
        print('  key=%-8d off=%-10d %s  ->  %s' % (k, off, old, new))
    with open(out, 'w', encoding='utf-8') as f:
        for k, off, old, new in plan:
            f.write(json.dumps({'key': k, 'off': off, 'old': old, 'new': new},
                               ensure_ascii=False) + '\n')
    print('LEDGER=%s' % out)
    if not apply:
        print('DRY|apply 需要 --apply 且游戏已退出')
        return 0
    if game_running():
        print('BLOCKED|game_running|先退出 AzurPromiliaJP.exe（mmap 独占，error 32 判例）')
        return 3
    dst = snap()
    print('SNAPSHOT=%s' % dst)
    fh = open(CUR, 'rb+')
    wrote = 0
    try:
        for k, off, old, new in plan:
            raw = struct.pack('<I', len(new.encode('utf-8'))) + new.encode('utf-8')
            enc = cur._sym(raw, off)
            fh.seek(off)
            fh.write(enc)
            wrote += 1
        fh.flush()
        os.fsync(fh.fileno())
    finally:
        fh.close()
    print('WROTE=%d / %d' % (wrote, len(plan)))
    # 重新解密读回核对（不重载整池，按区间逐条）
    ok = bad = 0
    with open(CUR, 'rb') as f2:
        for k, off, old, new in plan:
            ln = len(new.encode('utf-8'))
            f2.seek(off)
            blob = f2.read(4 + ln)
            # 解密用 cur 的 keys（keys 段未被改写，定相与写入一致）
            plain = cur._sym(blob, off)
            got = plain[4:4 + ln].decode('utf-8', 'replace')
            if got == new:
                ok += 1
            else:
                bad += 1
                if bad <= 5:
                    print('VERIFY_FAIL|key=%d off=%d got=%r' % (k, off, got))
    print('VERIFY ok=%d bad=%d' % (ok, bad))
    return 0 if bad == 0 else 4


if __name__ == '__main__':
    sys.exit(main())
