"""剧情文本「长度剖面」对齐：用逐行长度比在窗口内找局部偏移（无需 token 锚点）。

用法：
  py-run workspace:azupro/raw/azupro/tools/i18n_story_len.py [--jp-start 1536083] [--zh-start 1705758]
                                                   [--n 22800] [--w 20] [--step 10] [--out <pairs>]
输出：窗口偏移分布 / 配对统计 / pairs 文件（日文<TAB>中文）。
"""
import math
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


def main():
    args = sys.argv[1:]
    jp_start = 1536083
    zh_start = 1705758
    n = 22800
    W = 20
    STEP = 10
    out = ''
    if '--jp-start' in args:
        jp_start = int(args[args.index('--jp-start') + 1])
    if '--zh-start' in args:
        zh_start = int(args[args.index('--zh-start') + 1])
    if '--n' in args:
        n = int(args[args.index('--n') + 1])
    if '--w' in args:
        W = int(args[args.index('--w') + 1])
    if '--step' in args:
        STEP = int(args[args.index('--step') + 1])
    if '--out' in args:
        out = args[args.index('--out') + 1]
    jp = VPool(JP)
    zh = VPool(ZH)
    jp_lines = [jp.read_key(jp_start + i) or '' for i in range(n)]
    zh_lines = [zh.read_key(zh_start + i) or '' for i in range(n + 800)]
    L_jp = [max(1, len(s)) for s in jp_lines]
    L_zh = [max(1, len(s)) for s in zh_lines]

    def win_score(i0, d):
        tot = 0.0
        cnt = 0
        for i in range(i0, min(i0 + W, n)):
            j = i + d
            if j < 0 or j >= len(L_zh):
                return 1e9
            r = L_jp[i] / L_zh[j]
            if r < 0.1 or r > 10:
                tot += 25.0
            else:
                tot += (math.log(r) - 0.9) ** 2  # 期望 jp/zh ≈ e^0.9 ≈ 2.46
            cnt += 1
        return tot / max(1, cnt)

    offsets = []
    prev_d = 0
    for i0 in range(0, n, STEP):
        best = None
        for d in range(prev_d - 40, prev_d + 41):
            sc = win_score(i0, d)
            if best is None or sc < best[0]:
                best = (sc, d)
        offsets.append((i0, best[1]))
        prev_d = best[1]
    # 打印偏移变化
    changes = []
    last = None
    for i0, d in offsets:
        if d != last:
            changes.append((i0, d))
            last = d
    print('windows=%d offset_changes=%d' % (len(offsets), len(changes)))
    print('first_changes=%s' % (changes[:30],))
    # 逐行偏移（用窗口偏移，线性插值）
    def offset_at(i):
        # 找最近窗口
        k = min(len(offsets) - 1, i // STEP)
        return offsets[k][1]
    pairs = []
    ok = bad = 0
    for i in range(n):
        d = offset_at(i)
        j = i + d
        if j < 0 or j >= len(zh_lines):
            continue
        a, b = jp_lines[i], zh_lines[j]
        if not a or not b:
            continue
        ka, kb = has_kana(a), has_kana(b)
        if ka and not kb:
            ok += 1
            pairs.append((i, j, a, b))
        else:
            bad += 1
    print('pairs_ok=%d bad=%d (%.1f%%)' % (ok, bad, 100.0 * ok / max(1, ok + bad)))
    if out:
        with open(out, 'w', encoding='utf-8') as f:
            for i, j, a, b in pairs:
                f.write('%s\t%s\n' % (a.replace('\n', '\\n'), b.replace('\n', '\\n')))
        print('out=%s lines=%d' % (out, len(pairs)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
