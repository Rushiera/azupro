"""story_text 客户端行序 → 池 key 的线性映射验证（按客户端自己的行 id 对齐数据集中文）。

假设：池内 story_text 文本块 = 每行 1 个 key（Dialog_Detail），从 row id 10000101 的 key 1,536,083 起；
      客户端行 id = 数据集行 id（同 id 取中文），数据集多出的行不影响映射。

用法：py-run workspace:azupro/raw/azupro/tools/i18n_story_rowmap.py [--start-id 10000101] [--start-key 1536083] [--limit 40]
"""
import json
import sys

RUN = r'D:\Mau\WorkSpace\azupro\raw\azupro\run'
TOOLS = r'D:\Mau\WorkSpace\azupro\raw\azupro\tools'
sys.path.insert(0, RUN)
sys.path.insert(0, TOOLS)

import k166_read_table as K  # noqa: E402
from i18n_vstring_unappend import VPool  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

TABLE = r'D:\Mau\WorkSpace\azupro\raw\azupro\tables\Tables\story_text.json'
POOL = r'D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res\raw_base_package\sgxxa7se87k97fk2wumbma.r'


def has_kana(s):
    for ch in s:
        o = ord(ch)
        if 0x3040 <= o <= 0x30FF or 0x31F0 <= o <= 0x31FF:
            return True
    return False


def main():
    args = sys.argv[1:]
    start_id = 10000101
    start_key = 1536083
    limit = 40
    if '--start-id' in args:
        start_id = int(args[args.index('--start-id') + 1])
    if '--start-key' in args:
        start_key = int(args[args.index('--start-key') + 1])
    if '--limit' in args:
        limit = int(args[args.index('--limit') + 1])
    data = json.load(open(TABLE, encoding='utf-8'))
    by_id = {r['id']: r for r in data}
    dec, entries = K.load()
    t = K.Table(dec, entries['story_text'], 'story_text')
    keys = t.keys()
    i0 = keys.index(start_id)
    pool = VPool(POOL)
    n = len(keys)
    shown = 0
    stat = {'rows': 0, 'has_zh': 0, 'kana': 0, 'no_kana': 0, 'ratio_bad': 0, 'no_ds': 0}
    for i in range(i0, n):
        rid = keys[i]
        key = start_key + (i - i0)
        jp = pool.read_key(key)
        row = by_id.get(rid)
        zh = (row or {}).get('Dialog_Detail', '') if row else ''
        stat['rows'] += 1
        if row:
            if zh.strip():
                stat['has_zh'] += 1
        else:
            stat['no_ds'] += 1
        if jp is None:
            print('KEY_INVALID key=%d row=%s' % (key, rid))
            break
        kana = has_kana(jp)
        stat['kana' if kana else 'no_kana'] += 1
        if kana and zh.strip():
            r = len(jp.encode('utf-8')) / max(1, len(zh.encode('utf-8')))
            if r < 0.25 or r > 3.0:
                stat['ratio_bad'] += 1
        if shown < limit:
            print('key=%-9d row=%-10s ds=%-5s zh=%-28r jp=%r'
                  % (key, rid, 'Y' if row else 'N', zh[:26], jp[:70]))
            shown += 1
    print(stat)
    return 0


if __name__ == '__main__':
    sys.exit(main())
