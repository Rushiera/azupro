"""剧情文本跨版本双指针对齐（jp 池 ↔ 汉化补丁 zh 池），带插入/缺失重同步。

用法：
  py-run workspace:azupro/raw/azupro/tools/i18n_story_align2.py [--jp-start 1536083] [--zh-start 1705758]
                                                     [--max 30000] [--out <pairs文件>]
输出：配对统计 / 重同步事件 / 未配对样例 / 尾部（判块结束）。
pairs 文件：`日文<TAB>中文`（只写配对成功且 jp 含假名或双方无假名的行）。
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


def score(a, b):
    if not a or not b:
        return -1.0
    ka, kb = has_kana(a), has_kana(b)
    la, lb = len(a.encode('utf-8')), len(b.encode('utf-8'))
    r = la / max(1, lb)
    s = 0.0
    if ka and not kb:
        s += 1.0
    elif not ka and not kb:
        s += 0.5
    elif ka and kb:
        s -= 0.8
    else:
        s += 0.1
    if 0.45 <= r <= 3.5:
        s += 0.3
    elif r < 0.18 or r > 7.0:
        s -= 0.6
    # 结构标签/数字一致性（有则加分）
    for tag in ('<color', '<ruby', '<b>', '{', '%', '\\n'):
        if (tag in a) == (tag in b):
            s += 0.05
        else:
            s -= 0.1
    return s


def main():
    args = sys.argv[1:]
    jp_start = 1536083
    zh_start = 1705758
    mx = 30000
    out = ''
    if '--jp-start' in args:
        jp_start = int(args[args.index('--jp-start') + 1])
    if '--zh-start' in args:
        zh_start = int(args[args.index('--zh-start') + 1])
    if '--max' in args:
        mx = int(args[args.index('--max') + 1])
    if '--out' in args:
        out = args[args.index('--out') + 1]
    jp = VPool(JP)
    zh = VPool(ZH)
    i = 0
    j = 0
    pairs = []
    jp_skip = 0
    zh_skip = 0
    mism = 0
    events = []
    tail = []
    while i < mx:
        a = jp.read_key(jp_start + i)
        b = zh.read_key(zh_start + j)
        if a is None or b is None:
            break
        s0 = score(a, b)
        if s0 >= 0.85:
            pairs.append((jp_start + i, zh_start + j, a, b))
            i += 1
            j += 1
            continue
        a1 = jp.read_key(jp_start + i + 1)
        b1 = zh.read_key(zh_start + j + 1)
        s_jp_extra = score(a1, b) if a1 else -1   # jp 多一行
        s_zh_extra = score(a, b1) if b1 else -1   # zh 多一行
        if max(s_jp_extra, s_zh_extra) >= 0.85:
            if s_zh_extra >= s_jp_extra:
                zh_skip += 1
                events.append(('zh_extra', jp_start + i, zh_start + j, a[:30], b[:30]))
                j += 1
            else:
                jp_skip += 1
                events.append(('jp_extra', jp_start + i, zh_start + j, a[:30], b[:30]))
                i += 1
            continue
        # 三行窗口
        best = None
        for di in range(0, 3):
            for dj in range(0, 3):
                if di == 0 and dj == 0:
                    continue
                aa = jp.read_key(jp_start + i + di)
                bb = zh.read_key(zh_start + j + dj)
                sc = score(aa, bb) if (aa and bb) else -1
                if sc >= 0.85 and (best is None or sc > best[0]):
                    best = (sc, di, dj)
        if best:
            _, di, dj = best
            if dj > di:
                zh_skip += dj - di
            else:
                jp_skip += di - dj
            events.append(('window', jp_start + i, zh_start + j, a[:30], b[:30], di, dj))
            i += di
            j += dj
            continue
        mism += 1
        if len(tail) < 10:
            tail.append((jp_start + i, zh_start + j, a[:50], b[:50]))
        i += 1
        j += 1
        if mism >= 40:
            print('STOP: 40 mismatches at i=%d j=%d' % (i, j))
            break
    print('pairs=%d jp_skip=%d zh_skip=%d mismatch=%d events=%d' % (len(pairs), jp_skip, zh_skip, mism, len(events)))
    for e in events[:20]:
        print('  EV', e)
    for t in tail:
        print('  TAIL', t)
    if out:
        with open(out, 'w', encoding='utf-8') as f:
            for _, _, a, b in pairs:
                f.write('%s\t%s\n' % (a.replace('\n', '\\n'), b.replace('\n', '\\n')))
        print('out=%s lines=%d' % (out, len(pairs)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
