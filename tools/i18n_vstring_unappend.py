"""vstring 池「追加式」单条 / 批量回滚（对偶于 i18n_vstring_append.py）。

背景（D/12 §三十五 + F/2026-12-09_i18n-vstring-append-repoint）：
  写面 = raw_base_package/sgxxa7se87k97fk2wumbma.r
  追加式做法 = 新串追加到 content 末尾 + 把引用原串的 offset 表项改指新位置。
  回滚 = 把 offset 表项改回「备份里同 key 的值」（原串位置）。
  ⚠ 文件长度不减（追加的字节留在尾部成为孤儿，不被任何 key 引用）；头 totalBytes 不动
    （头只决定映射覆盖长度，覆盖孤儿无害）。要彻底瘦身走 i18n_vstring_restore.py（整文件回原文）。

几何（全部按头部字段求，不硬编码——可读任意版本）：
  content[0:24] = HashWR 头；VStringWR 头 = content[HashWR.startPosition + HashWR.totalBytes]
  VStringWR = (totalBytes, startPosition, offsetStartPosition, stringsStartPosition, stringsCount)
  offset 表 @ offsetStartPosition，每项 u32le = 字符串的文件绝对偏移

用法：
  py-run i18n_vstring_unappend.py --pairs <pairs文件>            # dry：报告多少条可回滚
  py-run i18n_vstring_unappend.py --pairs <pairs文件> --apply     # 回滚（游戏在跑即拒）
  py-run i18n_vstring_unappend.py --keys 1234,5678 --apply       # 按 key 回滚（到备份同 key 值）
  py-run i18n_vstring_unappend.py --list --pairs <pairs文件>      # 列出 landing 状态（不写）

判据：回滚后 key 重读 == 备份同 key 的串；与备份的差异只应剩「孤儿尾部 + 未被回滚的条目」。
"""
import os
import shutil
import struct
import subprocess
import sys
import time

from Crypto.Cipher import AES

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

BASE = 4120
BLK = 4096
BATCH = 16 << 20
KEY = bytes.fromhex('c622794f63860f3c6e18132e2f08892aff235ae89110595c1f1e3092c81cf297')
IV = bytes.fromhex('9774562a1898c9f71b4a3a0af29edfeb')

CUR = r'D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res\raw_base_package\sgxxa7se87k97fk2wumbma.r'
BAK = r'D:\Mau\WorkSpace\azupro\raw\azupro\vendor-backup\vstring_pool\sgxxa7se87k97fk2wumbma.r'
SNAP_DIR = r'D:\Mau\WorkSpace\azupro\raw\azupro\vendor-backup\vstring_pool'


class VPool(object):
    """vstring 容器：头派生几何 + 整段对称解密（XOR 掩码按 4 KB 块，绝对偏移定相）。"""

    def __init__(self, path, load_all=True):
        self.path = path
        self.size = os.path.getsize(path)
        with open(path, 'rb') as f:
            head = f.read(BASE + 4096)
            rest = f.read() if load_all else b''
        pt = AES.new(KEY, AES.MODE_CBC, IV).decrypt(head[8:8 + 4112])
        self.keys = pt[:4096]
        self._cache = {}
        self.plain = bytearray(self._sym(head[BASE:] + rest, BASE)) if load_all else bytearray()
        self.f = None

    def _mask(self, q0):
        k1 = self.keys[(q0 >> 12) & 0xFF]
        s = (q0 + k1) & 0xFFF
        m = self._cache.get(s)
        if m is None:
            m = self.keys[s:] + self.keys[:s]
            self._cache[s] = m
        return m

    def _sym(self, blob, base_off):
        """按真实 4 KB 块定相（块号 = 绝对位置 >> 12；块内相位 s = (q + k1) & 0xFFF）。

        🔴 2026-12-10 修：旧实现按「固定 4096 步长从 base_off 起切」，
        起点 BASE=4120 不 4 KB 对齐 ⇒ 每段末 24 B 跨入下一块却仍用上一块的 k1，
        该 24 B（绝对偏移 mod 4096 ∈ [0,23]）解密/加密双向错位。
        判据：与旧实现的 plain 差异只应落在 mod 4096 ∈ [0,23]。
        """
        n = len(blob)
        out = bytearray(n)
        i = 0
        while i < n:
            q = base_off + i
            blk = q >> 12
            take = min(n - i, ((blk + 1) << 12) - q)
            k1 = self.keys[blk & 0xFF]
            s = (q + k1) & 0xFFF
            m = self._cache.get(s)
            if m is None:
                m = self.keys[s:] + self.keys[:s]
                self._cache[s] = m
            seg = blob[i:i + take]
            out[i:i + take] = (int.from_bytes(seg, 'little')
                               ^ int.from_bytes(bytes(m[:take]), 'little')).to_bytes(take, 'little')
            i += take
        return bytes(out)

    def hdr(self):
        return struct.unpack_from('<6I', self.plain, 0)

    def vswr(self):
        h = self.hdr()
        return struct.unpack_from('<5I', self.plain, h[1] + h[0] - BASE)

    def geom(self):
        v = self.vswr()
        return v[2] - BASE, v[3] - BASE, v[4]

    def read_key(self, key):
        obase, _, n = self.geom()
        if key < 0 or key >= n:
            return None
        off = struct.unpack_from('<I', self.plain, obase + key * 4)[0]
        rel = off - BASE
        if rel < 0 or rel + 4 > len(self.plain):
            return None
        ln = struct.unpack_from('<I', self.plain, rel)[0]
        if ln == 0 or ln > 8192 or rel + 4 + ln > len(self.plain):
            return None
        return self.plain[rel + 4:rel + 4 + ln].decode('utf-8', 'replace')

    def iter_strings(self):
        obase, _, n = self.geom()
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
            yield key, off, plain[rel + 4:rel + 4 + ln].decode('utf-8', 'replace')

    def write_back(self):
        t0 = time.time()
        enc = self._sym(self.plain, BASE)
        with open(self.path, 'r+b') as wf:
            wf.seek(BASE)
            wf.write(enc)
            wf.flush()
        print('write_back|%d B @%d|%.1fs' % (len(enc), BASE, time.time() - t0))


def game_running():
    try:
        out = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq AzurPromiliaJP.exe'],
                             capture_output=True, text=True, timeout=15)
        return 'AzurPromiliaJP.exe' in (out.stdout or '')
    except Exception:
        return False


def diff_ranges(a, b):
    """4 KB 粗扫 + 块内细化，返回 [(start, end)]（文件绝对偏移）。"""
    n = min(len(a), len(b))
    out = []
    step = 65536
    for base in range(0, n, step):
        seg_a = a[base:base + step]
        seg_b = b[base:base + step]
        if seg_a == seg_b:
            continue
        # 细扫
        i = base
        end = base + max(len(seg_a), len(seg_b))
        while i < end:
            if i >= n or a[i] == b[i]:
                i += 1
                continue
            s = i
            while i < end and i < n and a[i] != b[i]:
                i += 1
            if out and s - out[-1][1] <= 64:
                out[-1] = (out[-1][0], i)
            else:
                out.append((s, i))
    if len(a) != len(b):
        out.append((n, max(len(a), len(b))))
    return out


def band(off):
    if off < BASE:
        return 'header'
    if off < 4144:
        return 'pad'
    if off < 6701420:
        return 'hash_buckets'
    if off < 30455744:
        return 'hash_entries'
    if off < 30455764:
        return 'vswr_header'
    if off < 36982992:
        return 'offset_table'
    return 'strings'


def cmd_diff(args):
    a = open(BAK, 'rb').read()
    b = open(CUR, 'rb').read()
    rs = diff_ranges(a, b)
    print('backup=%d current=%d ranges=%d' % (len(a), len(b), len(rs)))
    from collections import Counter
    cnt = Counter()
    for s, e in rs:
        cnt[band(s)] += 1
    print('bands=%s' % dict(cnt))
    total = sum(e - s for s, e in rs)
    print('changed_bytes=%d' % total)
    for s, e in rs[:40]:
        print('  [%d..%d) len=%d band=%s' % (s, e, e - s, band(s)))
    if len(rs) > 40:
        print('  ... (%d more)' % (len(rs) - 40))
    return 0


def parse_pairs(path):
    pairs = []
    for line in open(path, encoding='utf-8'):
        if not line.strip():
            continue
        p = line.rstrip('\n').split('\t')
        if len(p) < 2 or not p[0] or not p[1]:
            continue
        pairs.append((p[0], p[1]))
    return pairs


def cmd_pairs(args, apply):
    path = args[args.index('--pairs') + 1]
    pairs = parse_pairs(path)
    jp2zh = {}
    for jp, zh in pairs:
        jp2zh.setdefault(jp, zh)
    jpset = set(jp2zh)
    t0 = time.time()
    bak = VPool(BAK)
    print('backup_loaded|%.1fs|strings=%d' % (time.time() - t0, bak.geom()[2]))
    bmap = {}
    for key, off, text in bak.iter_strings():
        if text in jpset:
            bmap.setdefault(text, []).append((key, off))
    print('backup_matched|jp=%d/%d|keys=%d' % (len(bmap), len(jpset), sum(len(v) for v in bmap.values())))
    del bak
    t0 = time.time()
    cur = VPool(CUR)
    print('current_loaded|%.1fs|size=%d' % (time.time() - t0, cur.size))
    obase, _, _ = cur.geom()
    # 只核查候选 key
    cand = sorted({k for v in bmap.values() for k, _ in v})
    curtext = {}
    for k in cand:
        curtext[k] = cur.read_key(k)
    plan = []
    miss = []
    for jp, lst in sorted(bmap.items()):
        zh = jp2zh[jp]
        want = jp + '（' + zh + '）'
        hit = [(k, off) for k, off in lst if curtext.get(k) == want]
        if hit:
            plan.append((jp, zh, hit))
        else:
            got = curtext.get(lst[0][0])
            miss.append((jp, zh, got))
    print('rollback_plan=%d|not_landed=%d' % (len(plan), len(miss)))
    for jp, zh, got in miss[:5]:
        print('  MISS jp_len=%d want_len=%d got_head=%r' % (len(jp.encode()), len((jp + '（' + zh + '）').encode()), (got or '')[:24]))
    if '--list' in args:
        for jp, zh, hit in plan[:10]:
            print('  PLAN keys=%d jp=%r' % (len(hit), jp[:20]))
        return 0
    if not apply:
        print('DRY-RUN|no_write|elapsed=%.1fs' % (time.time() - t0))
        return 0
    if not plan:
        print('NOTHING_TO_ROLLBACK')
        return 1
    if game_running():
        print('REFUSED|game_running')
        return 2
    os.makedirs(SNAP_DIR, exist_ok=True)
    snap = os.path.join(SNAP_DIR, 'cur_%s.r' % time.strftime('%Y%m%d_%H%M%S'))
    shutil.copy2(CUR, snap)
    print('snapshot|%s' % snap)
    nkeys = 0
    for jp, zh, hit in plan:
        for k, bak_off in hit:
            struct.pack_into('<I', cur.plain, obase + k * 4, bak_off)
            nkeys += 1
    cur.write_back()
    fresh = VPool(CUR)
    ok = 0
    bad = 0
    for jp, zh, hit in plan:
        for k, _ in hit:
            got = fresh.read_key(k)
            if got == jp:
                ok += 1
            else:
                bad += 1
                if bad <= 5:
                    print('  VERIFY_FAIL key=%d got_head=%r' % (k, (got or '')[:24]))
    print('DONE|ok=%d|bad=%d|pairs=%d|keys=%d' % (ok, bad, len(plan), nkeys))
    return 0 if bad == 0 else 1


def cmd_keys(args, apply):
    raw = args[args.index('--keys') + 1]
    keys = [int(x) for x in raw.split(',') if x.strip()]
    bak = VPool(BAK)
    want = {k: (off, text) for k, off, text in bak.iter_strings() if k in set(keys)}
    del bak
    cur = VPool(CUR)
    obase, _, _ = cur.geom()
    print('keys=%d|found_in_backup=%d' % (len(keys), len(want)))
    for k in keys:
        print('  key=%d backup=%r current=%r' % (k, (want.get(k, (0, ''))[1])[:24], (cur.read_key(k) or '')[:24]))
    if not apply:
        print('DRY-RUN|no_write')
        return 0
    if game_running():
        print('REFUSED|game_running')
        return 2
    n = 0
    for k, (off, text) in want.items():
        struct.pack_into('<I', cur.plain, obase + k * 4, off)
        n += 1
    cur.write_back()
    fresh = VPool(CUR)
    ok = sum(1 for k, (off, t) in want.items() if fresh.read_key(k) == t)
    print('DONE|%d/%d' % (ok, n))
    return 0 if ok == n else 1


def main():
    args = sys.argv[1:]
    apply = '--apply' in args
    if '--diff' in args:
        return cmd_diff(args)
    if '--keys' in args:
        return cmd_keys(args, apply)
    if '--pairs' in args:
        return cmd_pairs(args, apply)
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main())
