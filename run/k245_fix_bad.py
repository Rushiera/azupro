"""批量修复「旧 _sym 写坏」的串（#167 数据面）。

判据（继承 2026-12-10 实测）：旧实现按固定 4096 步长从 BASE 起切、跨块复用上一块掩码
⇒ 写入跨 [0,23] 区的串，客户端读为垃圾。当前容器里 bad_utf8=51，其中 47 条为
「CUR 坏 + BAK 好」（我方写坏），4 条原始如此（NATIVE，不动）。

修复：对每条 USER_WROTE
  目标 = `中文（日文）`（中文来自 pairs 台账；查不到则回滚为日文原文，fail-safe）
  追加到 content 末尾（行首对齐 4 KB 安全区：起点 mod ∈ [0, 4096-need]），
  改 offset 表项 + VStringWR.totalBytes 累加，一次写回。

用法：
  py-run k245_fix_bad.py                 # dry：报告 47 条的目标文本
  py-run k245_fix_bad.py --apply         # 写回（游戏在跑即拒；整文件快照先行）
"""
import os
import shutil
import struct
import sys
import time

sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\raw\azupro\tools')
from i18n_vstring_unappend import BASE, BAK, CUR, SNAP_DIR, VPool, game_running  # noqa: E402

TOOLS = r'D:\Mau\WorkSpace\azupro\raw\azupro\tools'
PAIR_FILES = [
    '_pairs_clean.txt', '_pairs_dataset.tsv', '_pairs_static_lang.txt',
    '_i18n_append_test.txt', '_i18n_append_ui1.txt', '_i18n_append_ui2.txt',
    '_i18n_append_ui3.txt', '_i18n_append_batch4.txt', '_i18n_append_batch5.txt',
    '_i18n_append_fix2.txt',
]


def load_pairs():
    jp2zh = {}
    for name in PAIR_FILES:
        p = os.path.join(TOOLS, name)
        if not os.path.exists(p):
            continue
        n = 0
        with open(p, encoding='utf-8', errors='replace') as f:
            for line in f:
                line = line.rstrip('\n')
                if not line.strip():
                    continue
                parts = line.split('\t')
                if len(parts) < 2:
                    continue
                jp_field, zh = parts[0], parts[1]
                if not jp_field or not zh:
                    continue
                for jp in jp_field.split('|'):
                    if jp:
                        jp2zh.setdefault(jp, zh)
                n += 1
        print('pairs|%s|%d' % (name, n))
    return jp2zh


def bad_keys(cur, bak):
    """坏判据（2026-12-10 修）：CUR 串不可用 + BAK 同 key 合法 → 我方写坏。

    不可用 = len 越界/0/超大（旧 _sym 跨块写坏 len 第 4 字节），
            或 len 合法但 UTF-8 解码失败 / 含 U+FFFD。
    BAK 合法 = len 在 (0, 8192] 且解码无 U+FFFD（长串 >8192 视为合法原生，跳过）。
    """
    ob, sb, n = cur.geom()
    bo, _, bn = bak.geom()
    lt = len(cur.plain)
    blt = len(bak.plain)
    out = []
    for k in range(n):
        o = struct.unpack_from('<I', cur.plain, ob + k * 4)[0]
        r = o - BASE
        if r < 0 or r + 4 > lt:
            continue
        ln = struct.unpack_from('<I', cur.plain, r)[0]
        cur_ok = True
        if ln == 0 or ln > 8192 or r + 4 + ln > lt:
            cur_ok = False
        else:
            try:
                s = bytes(cur.plain[r + 4:r + 4 + ln]).decode('utf-8')
                if '\ufffd' in s:
                    cur_ok = False
            except UnicodeDecodeError:
                cur_ok = False
        if cur_ok:
            continue
        # BAK 对照
        boff = struct.unpack_from('<I', bak.plain, bo + k * 4)[0]
        br = boff - BASE
        if br < 0 or br + 4 > blt:
            continue
        bln = struct.unpack_from('<I', bak.plain, br)[0]
        if bln == 0 or bln > 8192 or br + 4 + bln > blt:
            continue  # 原生也这样 → 不动
        try:
            bv = bytes(bak.plain[br + 4:br + 4 + bln]).decode('utf-8')
        except UnicodeDecodeError:
            continue
        if '\ufffd' in bv:
            continue  # NATIVE
        out.append((k, o, ln, bv))
    return out


def main():
    args = sys.argv[1:]
    apply = '--apply' in args
    jp2zh = load_pairs()
    cur = VPool(CUR)
    bak = VPool(BAK)
    bad = bad_keys(cur, bak)
    print('user_wrote_bad=%d' % len(bad))

    plan = []
    for k, o, ln, jp in bad:
        zh = jp2zh.get(jp)
        tgt = (zh + '（' + jp + '）') if zh else jp
        plan.append((k, o, jp, zh, tgt))
        print('key=%-8d old_off=%-10d mod=%4d jp=%r' % (k, o, o % 4096, jp[:34]))
        print('   zh=%r' % ((zh or '')[:40],))
        print('   tgt=%r' % (tgt[:44],))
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

    ob, sb, n = cur.geom()
    h = cur.hdr()
    w = cur.vswr()
    wpos = h[1] + h[0] - BASE
    total = 0
    moved = 0
    for k, old_off, jp, zh, tgt in plan:
        tb = tgt.encode('utf-8')
        need = 4 + len(tb)
        pos = BASE + len(cur.plain)
        mod = pos % 4096
        if mod + need > 4096:
            pad = 4096 - mod
            cur.plain += b'\x00' * pad
            total += pad
            pos = BASE + len(cur.plain)
            mod = pos % 4096
        assert mod + need <= 4096, 'still-cross' 
        cur.plain += struct.pack('<I', len(tb)) + tb
        struct.pack_into('<I', cur.plain, ob + k * 4, pos)
        total += need
        moved += 1
    struct.pack_into('<I', cur.plain, wpos, w[0] + total)
    cur.write_back()
    print('moved=%d|added_bytes=%d' % (moved, total))

    fresh = VPool(CUR)
    ok = 0
    badn = 0
    ob2, _, _ = fresh.geom()
    for k, old_off, jp, zh, tgt in plan:
        got = fresh.read_key(k)
        off2 = struct.unpack_from('<I', fresh.plain, ob2 + k * 4)[0]
        if got == tgt and (off2 % 4096) + 4 + len(tgt.encode('utf-8')) <= 4096:
            ok += 1
        else:
            badn += 1
            print('VERIFY_FAIL|key=%d off=%d mod=%d got=%r' % (k, off2, off2 % 4096, (got or '')[:40]))
    print('DONE|ok=%d|bad=%d|size=%d|totalBytes=%d'
          % (ok, badn, os.path.getsize(CUR), fresh.vswr()[0]))
    return 0 if badn == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
