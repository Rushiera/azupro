"""vstring 池「按整串替换」工具（dry 先行）。

背景（D/12 §三十五）：
  3075915 vstring 容器 = raw_base_package/sgxxa7se87k97fk2wumbma.r（129,547,005 B）
  [8 B 前缀][4112 B AES-CBC → 4096 B keys][@4120 起 XOR]
  offset 表 @文件 30,451,668（1,674,319 项 × 4 B，表项 = 文件绝对偏移）
  string = [u32 len][len B UTF-8] @ offset

用法：
  --scan <needles文件>                 列出包含 needle 的整串（按 offset 表遍历，dry）
  --replace <pairs文件> [--apply]      pairs 每行 `旧<TAB>新`；新长度必须 ≤ 旧
判据：命中处数 / 命中是字符串起点 / 新 ≤ 旧 / 写后重读 == 新。
"""
import os
import struct
import sys

from Crypto.Cipher import AES

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

LOCAL = r'D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res\raw_base_package\sgxxa7se87k97fk2wumbma.r'
KEY = bytes.fromhex('c622794f63860f3c6e18132e2f08892aff235ae89110595c1f1e3092c81cf297')
IV = bytes.fromhex('9774562a1898c9f71b4a3a0af29edfeb')
BASE = 4120
OFF_TABLE_FILE = 30_451_668
BUCKETS = 1_674_319
BLK = 4096
BATCH = 4 << 20
BACKUP = r'D:\Mau\WorkSpace\azupro\raw\azupro\vendor-backup\vstring_pool\sgxxa7se87k97fk2wumbma.r'


class Pool(object):
    def __init__(self):
        self.f = open(LOCAL, 'rb')
        head = self.f.read(BASE + 4096)
        pt = AES.new(KEY, AES.MODE_CBC, IV).decrypt(head[8:8 + 4112])
        self.keys = pt[:4096]
        self.size = os.path.getsize(LOCAL)
        self._cache = {}
        # 解密全 content（文件 4120 起）
        self.plain = bytearray(self._decrypt_seg(BASE, self.size - BASE))

    def _mask(self, q0):
        k1 = self.keys[(q0 >> 12) & 0xFF]
        s = (q0 + k1) & 0xFFF
        m = self._cache.get(s)
        if m is None:
            m = self.keys[s:] + self.keys[:s]
            self._cache[s] = m
        return m

    def _decrypt_seg(self, base_off, n):
        self.f.seek(base_off)
        blob = self.f.read(n)
        out = bytearray()
        for off in range(0, n, BATCH):
            take = min(BATCH, n - off)
            q0 = base_off + off
            seg = blob[off:off + take]
            m = bytearray(take)
            for bo in range(0, take, BLK):
                lnb = min(BLK, take - bo)
                m[bo:bo + lnb] = self._mask(self_start(q0, bo))[:lnb]
            val = int.from_bytes(seg, 'little') ^ int.from_bytes(bytes(m), 'little')
            out += val.to_bytes(take, 'little')
        return bytes(out)

    def _encrypt_seg(self, base_off, plain):
        n = len(plain)
        out = bytearray()
        for off in range(0, n, BATCH):
            take = min(BATCH, n - off)
            q0 = base_off + off
            seg = plain[off:off + take]
            m = bytearray(take)
            for bo in range(0, take, BLK):
                lnb = min(BLK, take - bo)
                m[bo:bo + lnb] = self._mask(self_start(q0, bo))[:lnb]
            val = int.from_bytes(seg, 'little') ^ int.from_bytes(bytes(m), 'little')
            out += val.to_bytes(take, 'little')
        return bytes(out)

    def iter_strings(self):
        """按 offset 表遍历：yield (file_off, length, bytes)。"""
        base = OFF_TABLE_FILE - BASE
        plain = self.plain
        n = len(plain)
        for key in range(BUCKETS):
            off = struct.unpack_from('<I', plain, base + key * 4)[0]
            rel = off - BASE
            if rel < 0 or rel + 4 >= n:
                continue
            ln = struct.unpack_from('<I', plain, rel)[0]
            if ln == 0 or ln > 8192 or rel + 4 + ln > n:
                continue
            yield off, ln, plain[rel + 4:rel + 4 + ln]

    def write_back(self):
        enc = self._encrypt_seg(BASE, self.plain)
        with open(LOCAL, 'r+b') as wf:
            wf.seek(BASE)
            wf.write(enc)
            wf.flush()
        print('write_back|%d B @%d' % (len(enc), BASE))


def self_start(q0, bo):
    return q0 + bo


def main():
    args = sys.argv[1:]
    pool = Pool()
    if '--scan' in args:
        p = args[args.index('--scan') + 1]
        needles = [x.strip() for x in open(p, encoding='utf-8').read().split('\n') if x.strip()]
        nbs = [(n, n.encode('utf-8')) for n in needles]
        hits = {n: [] for n in needles}
        total = 0
        for off, ln, b in pool.iter_strings():
            total += 1
            for name, nb in nbs:
                if nb in b:
                    hits[name].append((off, ln, b.decode('utf-8', 'replace')))
        print('iterated=%d strings' % total)
        out_lines = []
        for name in needles:
            print('\n-- %r: hits=%d' % (name, len(hits[name])))
            out_lines.append('== %s hits=%d' % (name, len(hits[name])))
            for off, ln, s in hits[name][:6]:
                print('   file=%-11d len=%-4d exact=%-5s %r' % (off, ln, s == name, s[:100]))
            for off, ln, s in hits[name]:
                out_lines.append('%s\t%d\t%d\t%s' % (s.replace('\n', ' '), off, ln,
                                                     'EXACT' if s == name else ''))
        if '--out' in args:
            op = args[args.index('--out') + 1]
            open(op, 'w', encoding='utf-8').write('\n'.join(out_lines))
            print('out|%s|%d lines' % (op, len(out_lines)))
        return 0
    if '--replace' in args:
        p = args[args.index('--replace') + 1]
        pairs = []
        for line in open(p, encoding='utf-8').read().split('\n'):
            if not line.strip():
                continue
            old, _, new = line.partition('\t')
            if old and new:
                pairs.append((old, new))
        ob = {o: o.encode('utf-8') for o, _ in pairs}
        nbmap = {o: n.encode('utf-8') for o, n in pairs}
        hits = {o: [] for o, _ in pairs}
        for off, ln, b in pool.iter_strings():
            for o in ob:
                if b == ob[o]:
                    hits[o].append((off, ln))
        plan = []
        for old, new in pairs:
            fits = len(nbmap[old]) <= len(ob[old])
            print('\n-- %r -> %r  exact_hits=%d old=%dB new=%dB fits=%s'
                  % (old, new, len(hits[old]), len(ob[old]), len(nbmap[old]), fits))
            for off, ln in hits[old][:5]:
                print('   file=%d len=%d' % (off, ln))
            if len(hits[old]) == 1 and fits:
                plan.append((hits[old][0][0], len(ob[old]), nbmap[old]))
        print('\nplan=%d' % len(plan))
        if '--apply' not in args:
            print('DRY-RUN|no_write')
            return 0
        if not plan:
            print('NOTHING_TO_DO')
            return 1
        if not os.path.isfile(BACKUP):
            os.makedirs(os.path.dirname(BACKUP), exist_ok=True)
            import shutil
            shutil.copy2(LOCAL, BACKUP)
            print('backup|%s' % BACKUP)
        for off, old_len, nb in plan:
            rel = off - BASE
            struct.pack_into('<I', pool.plain, rel, len(nb))
            pool.plain[rel + 4:rel + 4 + len(nb)] = nb
            print('patched file=%d old_len=%d new_len=%d' % (off, old_len, len(nb)))
        pool.write_back()
        fresh = Pool()
        ok = 0
        for off, old_len, nb in plan:
            rel = off - BASE
            ln = struct.unpack_from('<I', fresh.plain, rel)[0]
            s = fresh.plain[rel + 4:rel + 4 + ln].decode('utf-8', 'replace')
            good = (s == nb.decode('utf-8'))
            ok += 1 if good else 0
            print('verify file=%d -> %r %s' % (off, s[:40], 'OK' if good else 'MISMATCH'))
        print('DONE|%d/%d' % (ok, len(plan)))
        return 0 if ok == len(plan) else 1
    print('usage: --scan <file> | --replace <pairs> [--apply]')
    return 2


if __name__ == '__main__':
    sys.exit(main())
