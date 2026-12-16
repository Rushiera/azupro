"""统计 story_text 数据集的非空文本单元格数（Dialog + Option0..7），用于估算池内块长度。

用法：py-run workspace:azupro/raw/azupro/tools/i18n_story_stats.py
"""
import json

try:
    import sys
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

TABLE = r'D:\Mau\WorkSpace\azupro\raw\azupro\tables\Tables\story_text.json'
TEXT_COLS = ['Dialog_Detail', 'Option0', 'Option1', 'Option2', 'Option3', 'Option4', 'Option5',
             'Option6', 'Option7']


def main():
    data = json.load(open(TABLE, encoding='utf-8'))
    n_rows = len(data)
    cells = 0
    dialog = 0
    opts = 0
    empty_dialog = 0
    opt_rows = 0
    for r in data:
        has_opt = False
        for col in TEXT_COLS:
            v = (r.get(col) or '').strip()
            if not v:
                continue
            cells += 1
            if col == 'Dialog_Detail':
                dialog += 1
            else:
                opts += 1
                has_opt = True
        if not (r.get('Dialog_Detail') or '').strip():
            empty_dialog += 1
        if has_opt:
            opt_rows += 1
    print('rows=%d cells=%d dialog=%d options=%d opt_rows=%d empty_dialog=%d'
          % (n_rows, cells, dialog, opts, opt_rows, empty_dialog))
    ids = sorted(r['id'] for r in data)
    print('id_min=%d id_max=%d' % (ids[0], ids[-1]))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
