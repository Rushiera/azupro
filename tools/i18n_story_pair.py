"""剧情文本跨版本「同偏移」配对：我们的 jp 池 ↔ 汉化补丁的 zh 池（只读）。

前提（2026-12-10 实测）：两边的 story_text 文本块都是连续段，且起始偏移对应同一行：
  jp 块起点 = key 1,536,083（row 10000101 Dialog）
  zh 块起点 = key 1,705,758（同一条「万籁寂静的源初」）

用法：
  py-run workspace:azupro/raw/azupro/tools/i18n_story_pair.py [--jp-start 1536083] [--zh-start 1705758] [--n 3000]
输出：逐段统计 + 不匹配样例（jp 无假名 / zh 有假名 / 长度比异常）。
"""
import sys

sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\raw\azupro\tools')
from i18n_vstring_unappend import VPool  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

JP = r'D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res\raw_base_package\sgxxa7se87k97fk2wumbma.r'
ZH = r'D:\Mau\WorkSpace\azupro\raw\azupro\raw\external\zhcn_patch_r3_3219598\payload\jp_game\.res\raw_base_package\BundleFiles\z5xzl3cg6ao0ilpbzykexg.r'


def has_kana(s):
    for ch in s:
        o = ord(ch)
        if 0x3040 <= o <= 0x30FF or 0x31F0 <= o <= 0x31FF:
            return True
    return False


def has_han(s):
    for ch in s:
        o = ord(ch)
        if 0x3400 <= o <= 0x9FFF or 0xF900 <= o <= 0xFAFF:
            return True
    return False


def main():
    args = sys.argv[1:]
    jp_start = 1536083
    zh_start = 1705758
    n = 3000
    if '--jp-start' in args:
        jp_start = int(args[args.index('--jp-start') + 1])
    if '--zh-start' in args:
        zh_start = int(args[args.index('--zh-start') + 1])
    if '--n' in args:
        n = int(args[args.index('--n') + 1])
    jp = VPool(JP)
    zh = VPool(ZH)
    ok = 0
    jp_no_kana = 0
    zh_kana = 0
    ratio_bad = 0
    bad_samples = []
    for i in range(n):
        a = jp.read_key(jp_start + i)
        b = zh.read_key(zh_start + i)
        if a is None or b is None:
            print('KEY_INVALID at i=%d (jp=%s zh=%s)' % (i, a is None, b is None))
            break
        ka = has_kana(a)
        kb = has_kana(b)
        good = ka and not kb
        if good:
            ok += 1
        else:
            if not ka:
                jp_no_kana += 1
            if kb:
                zh_kana += 1
            if len(bad_samples) < 12:
                bad_samples.append((i, a, b))
        if ka and not kb:
            ra = len(a.encode('utf-8'))
            rb = len(b.encode('utf-8'))
            if rb > 0 and (ra / rb < 0.35 or ra / rb > 4.0):
                ratio_bad += 1
    print('n=%d ok=%d (%.1f%%) jp_no_kana=%d zh_kana=%d ratio_bad=%d'
          % (n, ok, 100.0 * ok / max(1, n), jp_no_kana, zh_kana, ratio_bad))
    for i, a, b in bad_samples:
        print('  i=%-5d jp=%r zh=%r' % (i, a[:60], b[:60]))
    return 0


if __name__ == '__main__':
    sys.exit(main())
