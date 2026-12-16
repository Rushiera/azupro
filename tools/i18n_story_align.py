"""剧情文本「表行 → 池 key」顺序对齐（只读）。

假设（2026-12-10 发现，待全量验证）：
  story_text 的**非空 Dialog_Detail / OptionN** 在 vstring 池里按行序连续存放（一单元格一 key），
  Speaker_Name / VoiceEventId 不在这个块里。
  story_text 的块从 key 1,536,083（row id 10000101 的 Dialog）起。

用法：
  py-run workspace:azupro/raw/azupro/tools/i18n_story_align.py [--start-id 10000101] [--start-key 1536083] [--rows 40]
  py-run workspace:azupro/raw/azupro/tools/i18n_story_align.py --full        # 全量对齐统计（不打印逐条）
输出：逐条 row / 列 / 中文 / 日文；--full 时给统计与前后样例。
"""
import json
import sys

sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\raw\azupro\tools')
from i18n_vstring_unappend import VPool  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

TABLE = r'D:\Mau\WorkSpace\azupro\raw\azupro\tables\Tables\story_text.json'
POOL = r'D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res\raw_base_package\sgxxa7se87k97fk2wumbma.r'
TEXT_COLS = ['Dialog_Detail', 'Option0', 'Option1', 'Option2', 'Option3', 'Option4', 'Option5',
             'Option6', 'Option7']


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
    rows = 40
    full = '--full' in args
    if '--start-id' in args:
        start_id = int(args[args.index('--start-id') + 1])
    if '--start-key' in args:
        start_key = int(args[args.index('--start-key') + 1])
    if '--rows' in args:
        rows = int(args[args.index('--rows') + 1])
    data = json.load(open(TABLE, encoding='utf-8'))
    by_id = {r['id']: r for r in data}
    order = sorted(r['id'] for r in data if r['id'] >= start_id)
    pool = VPool(POOL)
    key = start_key
    cells = 0
    no_kana = 0
    samples = []
    last = None
    for rid in order:
        row = by_id[rid]
        for col in TEXT_COLS:
            zh = (row.get(col) or '').strip()
            if not zh:
                continue
            s = pool.read_key(key)
            if s is None:
                print('KEY_INVALID key=%d row=%s col=%s' % (key, rid, col))
                return 1
            kana = has_kana(s)
            if not kana:
                no_kana += 1
            if (not full and cells < rows) or (full and (cells < 5 or cells % 5000 == 0)):
                print('key=%-9d row=%-10s %-14s zh=%-26r jp=%r%s'
                      % (key, rid, col, zh[:24], s[:70], '' if kana else '  <<< NO_KANA'))
            cells += 1
            last = (key, rid, col, zh, s)
            key += 1
    print('cells=%d consumed, next_key=%d, no_kana=%d (%.1f%%)'
          % (cells, key, no_kana, 100.0 * no_kana / max(1, cells)))
    if last:
        print('last: key=%d row=%s col=%s zh=%r jp=%r' % last)
    return 0


if __name__ == '__main__':
    sys.exit(main())
