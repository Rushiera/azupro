"""检查指定 story_text 行 id 在「客户端行序 → 池 key」映射下的日文，与数据集中文对照。

用法：py-run workspace:azupro/raw/azupro/tools/i18n_story_check.py <rowId> [rowId2 ...]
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
START_ID = 10000101
START_KEY = 1536083


def main():
    ids = [int(x) for x in sys.argv[1:]]
    data = json.load(open(TABLE, encoding='utf-8'))
    by_id = {r['id']: r for r in data}
    dec, entries = K.load()
    t = K.Table(dec, entries['story_text'], 'story_text')
    keys = t.keys()
    i0 = keys.index(START_ID)
    pool = VPool(POOL)
    for rid in ids:
        idx = keys.index(rid)
        key = START_KEY + (idx - i0)
        jp = pool.read_key(key)
        zh = (by_id.get(rid) or {}).get('Dialog_Detail', '')
        print('row=%s idx=%d key=%d jp=%r zh=%r' % (rid, idx, key, jp, zh))
        # 前后各 2 行
        for d in (-2, -1, 1, 2):
            k2 = key + d
            r2 = keys[idx + d] if 0 <= idx + d < len(keys) else None
            jp2 = pool.read_key(k2)
            zh2 = (by_id.get(r2) or {}).get('Dialog_Detail', '') if r2 else ''
            print('   %+d key=%d row=%s jp=%r zh=%r' % (d, k2, r2, jp2, zh2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
