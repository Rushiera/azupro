"""扫 MJLog 的 ReadString Error 行：key / offset / size / remaining 统计（#167）。

判据用途：offset mod 4096 落在 4093..4095（len 字段跨 4 KB 块边界）的比例——
若报错项几乎全跨块，则「客户端块缓冲跨边界拼接」是主因（假设 H1）。

用法：py-run k240_rs_err.py [log ...]
"""
import os
import re
import sys

LOG_DIR = r'D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\PersistentDataPath\Log'
DEFAULT = [
    os.path.join(LOG_DIR, 'MJLog_2026_1209_2242_59.log'),
    os.path.join(LOG_DIR, 'MJLog_2026_1210_0332_51.log'),
]

RE_KEYS = re.compile(r'ReadString Error: key (\d+), offset (\d+)')
RE_SIZE = re.compile(r'ReadString Error: size\s+(-?\d+) > (\d+)')


def main():
    logs = sys.argv[1:] or DEFAULT
    for lg in logs:
        if not os.path.exists(lg):
            print('MISS|%s' % lg)
            continue
        pairs = []
        sizes = []
        with open(lg, encoding='utf-8', errors='replace') as f:
            for line in f:
                m = RE_KEYS.search(line)
                if m:
                    pairs.append((int(m.group(1)), int(m.group(2))))
                m2 = RE_SIZE.search(line)
                if m2:
                    sizes.append((int(m2.group(1)), int(m2.group(2))))
        print('[%s] key_errors=%d size_errors=%d' % (os.path.basename(lg), len(pairs), len(sizes)))
        st = {'b0_4': 0, 'b4_4092': 0, 'b4093': 0, 'b4094': 0, 'b4095': 0}
        for k, o in pairs:
            r = o % 4096
            if r == 0:
                st['b0_4'] += 1     # len 4 B 正好从块头开始（不跨）
            elif r >= 4093:
                st['b%d' % r] += 1  # 跨块
            else:
                st['b4_4092'] += 1
        print('  mod4096=%s' % st)
        uniq = {}
        for k, o in pairs:
            uniq[(k, o)] = uniq.get((k, o), 0) + 1
        print('  uniq=%d' % len(uniq))
        for (k, o), c in list(uniq.items())[:20]:
            print('    key=%d offset=%d mod4096=%d x%d' % (k, o, o % 4096, c))
        for s, rem in sizes[:10]:
            print('    size=%d remaining=%d' % (s, rem))
    return 0


if __name__ == '__main__':
    sys.exit(main())
