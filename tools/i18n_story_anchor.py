"""剧情文本「锚点配对」：用数字/占位符/颜色标签等唯一签名，把 jp 块与 zh 块钉在一起。

原理：签名（digits / {占位} / <color=…> / % ）在两版之间通常保持不变；
      签名在 zh 块内唯一 → 该 jp 行与 zh 行的对应关系可信。
      锚点之间的行按「局部偏移」成对（偏移 = zh_idx - jp_idx），再用 kana/han 校验。

用法：
  py-run workspace:azupro/raw/azupro/tools/i18n_story_anchor.py [--jp-start 1536083] [--zh-start 1705758]
                                                     [--n 22800] [--out <pairs文件>]
输出：锚点数 / 分段偏移 / 配对统计 / pairs 文件。
"""
import re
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


TOK = re.compile(r'\{[^}]+\}|<color[^>]*>|</color>|<b>|</b>|<i>|</i>|\d+|%')


def sig(s):
    return tuple(sorted(TOK.findall(s)))


def main():
    args = sys.argv[1:]
    jp_start = 1536083
    zh_start = 1705758
    n = 22800
    out = ''
    if '--jp-start' in args:
        jp_start = int(args[args.index('--jp-start') + 1])
    if '--zh-start' in args:
        zh_start = int(args[args.index('--zh-start') + 1])
    if '--n' in args:
        n = int(args[args.index('--n') + 1])
    if '--out' in args:
        out = args[args.index('--out') + 1]
    jp = VPool(JP)
    zh = VPool(ZH)
    jp_lines = [jp.read_key(jp_start + i) or '' for i in range(n)]
    zh_lines = [zh.read_key(zh_start + i) or '' for i in range(n + 600)]
    # zh 签名索引（唯一）
    zh_sig = {}
    for j, s in enumerate(zh_lines):
        g = sig(s)
        if not g:
            continue
        zh_sig.setdefault(g, []).append(j)
    anchors = []
    for i, s in enumerate(jp_lines):
        g = sig(s)
        if not g:
            continue
        cand = zh_sig.get(g)
        if cand and len(cand) == 1:
            anchors.append((i, cand[0]))
    # 去交叉：按 jp 序贪心保留 zh 也递增的锚
    clean = []
    last_j = -1
    for i, j in anchors:
        if j > last_j:
            clean.append((i, j))
            last_j = j
    print('anchors_raw=%d anchors_clean=%d' % (len(anchors), len(clean)))
    if len(clean) < 10:
        print('too few anchors')
        return 1
    # 分段偏移
    pairs = []
    segs = []
    for k in range(len(clean) - 1):
        i0, j0 = clean[k]
        i1, j1 = clean[k + 1]
        d = j0 - i0
        segs.append((i0, i1, d))
        for i in range(i0, i1):
            j = i + d
            if 0 <= j < len(zh_lines):
                pairs.append((i, j, jp_lines[i], zh_lines[j]))
    # 最后一段
    i0, j0 = clean[-1]
    d = j0 - i0
    segs.append((i0, n, d))
    for i in range(i0, n):
        j = i + d
        if 0 <= j < len(zh_lines):
            pairs.append((i, j, jp_lines[i], zh_lines[j]))
    # 统计
    ok = 0
    bad = 0
    for i, j, a, b in pairs:
        ka, kb = has_kana(a), has_kana(b)
        if ka and not kb:
            ok += 1
        else:
            bad += 1
    print('pairs=%d ok=%d bad=%d (%.1f%%) segs=%d' % (len(pairs), ok, bad, 100.0 * ok / max(1, len(pairs)), len(segs)))
    # 偏移变化点
    changes = []
    prev = None
    for i0, i1, d in segs:
        if d != prev:
            changes.append((i0, d))
            prev = d
    print('offset_changes=%d first20=%s' % (len(changes), changes[:20]))
    if out:
        with open(out, 'w', encoding='utf-8') as f:
            for i, j, a, b in pairs:
                if has_kana(a) and not has_kana(b) and a and b:
                    f.write('%s\t%s\n' % (a.replace('\n', '\\n'), b.replace('\n', '\\n')))
        print('out=%s lines=%d' % (out, sum(1 for i, j, a, b in pairs if has_kana(a) and not has_kana(b) and a and b)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
