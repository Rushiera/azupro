"""剧情块 ↔ 数据集单元格：精确同文锚点探测（只读）。

思路：两版之间**逐字节相同**的单元格（虚构语 / 纯数字 / ASCII / 免翻译行）是强锚点。
若锚点足够密且单调，就能分段把「行级 DP」限制在窄带里。
用法：py-run workspace:azupro/raw/azupro/tools/i18n_story_anchor2.py [--minlen 4]
"""
import json
import sys

sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\raw\azupro\tools')
from i18n_vstring_unappend import VPool  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

POOL = r'D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res\raw_base_package\sgxxa7se87k97fk2wumbma.r'
TABLE = r'D:\Mau\WorkSpace\azupro\raw\azupro\tables\Tables\story_text.json'
START_KEY = 1536083
START_ROW = 10000101
COLS = ['Dialog_Detail'] + ['Option%d' % i for i in range(8)]
N_BLOCK = 21960


def anchor_blocks(zhname, minlen):
    """jp 块 ↔ 另一池块：逐字节同文锚点（虚构语 / 数字 / 未翻译行）。"""
    import os
    jp = []
    for line in open(os.path.join(r'D:\Mau\WorkSpace\azupro\raw\azupro\tools', '_story_block_jp.jsonl'), encoding='utf-8'):
        jp.append(json.loads(line)['t'] or '')
    zh = []
    for line in open(os.path.join(r'D:\Mau\WorkSpace\azupro\raw\azupro\tools', zhname), encoding='utf-8'):
        zh.append(json.loads(line)['t'] or '')
    pos = {}
    dup = set()
    for i, v in enumerate(zh):
        if len(v) < minlen:
            continue
        if v in pos:
            dup.add(v)
        pos.setdefault(v, []).append(i)
    for d in list(dup):
        pos.pop(d, None)
    anchors = []
    for i, t in enumerate(jp):
        if len(t) < minlen:
            continue
        hit = pos.get(t)
        if hit and len(hit) == 1:
            anchors.append((i, hit[0]))
    print('zh=%s|rows=%d|unique_texts=%d|anchors=%d|jp_rows=%d'
          % (zhname, len(zh), len(pos), len(anchors), len(jp)))
    if not anchors:
        return 0
    viol = sum(1 for a, b in zip(anchors, anchors[1:]) if b[1] <= a[1])
    deltas = [j - i for i, j in anchors]
    print('monotonic_violations=%d delta(min/max)=%d/%d' % (viol, min(deltas), max(deltas)))
    seg = max(1, len(jp) // 10)
    for s in range(0, len(jp), seg):
        part = [(i, j) for i, j in anchors if s <= i < s + seg]
        print('  seg %6d..%6d anchors=%-4d %s'
              % (s, s + seg - 1, len(part),
                 ('delta %+d..%+d' % (part[0][1] - part[0][0], part[-1][1] - part[-1][0])) if part else ''))
    for i, j in anchors[:5]:
        print('  sample i=%d j=%d %r' % (i, j, zh[j][:30]))
    return 0


def main():
    a = sys.argv[1:]
    minlen = int(a[a.index('--minlen') + 1]) if '--minlen' in a else 4
    if '--zh-block' in a:
        # 锚点改为「jp 池块 ↔ 另一容器块（同文）」，用 blockdump 导出的两个 jsonl
        jb = a[a.index('--zh-block') + 1]
        return anchor_blocks(jb, minlen)
    ds = json.load(open(TABLE, encoding='utf-8'))
    cells = []
    for r in ds:
        if r['id'] < START_ROW:
            continue
        for col in COLS:
            v = (r.get(col) or '').strip()
            if v:
                cells.append((r['id'], col, v))
    pos = {}
    dup = set()
    for i, (rid, col, v) in enumerate(cells):
        if len(v) < minlen:
            continue
        if v in pos:
            dup.add(v)
        pos.setdefault(v, []).append(i)
    for d in list(dup):
        pos.pop(d, None)
    pool = VPool(POOL)
    anchors = []
    for idx in range(N_BLOCK):
        t = pool.read_key(START_KEY + idx)
        if not t or len(t) < minlen:
            continue
        hit = pos.get(t)
        if hit and len(hit) == 1:
            anchors.append((idx, hit[0]))
    print('dataset_unique_texts=%d  anchors=%d  block=%d' % (len(pos), len(anchors), N_BLOCK))
    if not anchors:
        return 0
    # 单调性 & 分段覆盖
    viol = sum(1 for a, b in zip(anchors, anchors[1:]) if b[1] <= a[1])
    print('monotonic_violations=%d' % viol)
    deltas = [j - i for i, j in anchors]
    print('delta(min/max)=%d/%d' % (min(deltas), max(deltas)))
    seg = max(1, N_BLOCK // 10)
    for s in range(0, N_BLOCK, seg):
        part = [(i, j) for i, j in anchors if s <= i < s + seg]
        if part:
            print('  seg %6d..%6d  anchors=%-4d  delta %+d..%+d'
                  % (s, s + seg - 1, len(part), part[0][1] - part[0][0], part[-1][1] - part[-1][0]))
        else:
            print('  seg %6d..%6d  anchors=0' % (s, s + seg - 1))
    for k in range(0, min(8, len(anchors))):
        i, j = anchors[k]
        print('  sample i=%d j=%d text=%r' % (i, j, cells[j][2][:30]))
    for k in range(max(0, len(anchors) - 4), len(anchors)):
        i, j = anchors[k]
        print('  tail   i=%d j=%d text=%r' % (i, j, cells[j][2][:30]))
    return 0


if __name__ == '__main__':
    sys.exit(main())
