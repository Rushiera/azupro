# -*- coding: utf-8 -*-
"""k265 —— 扫最新 MJLog 尾部，抓某标记的行（只读）。

为什么单独一个：powershell 工具禁管道，`Select-String -Tail` 用不了；
游戏日志单份可达数 MB~数十 MB，整份 grep 慢且没必要。

用法：py-run k265_log_tail_scan.py AZU_WM::CALL [尾字节数]
判据：输出 `HITS=<n>` + 逐行；`LAST=` 给最后一条命中的偏移。
"""
import glob
import os
import sys

LOG_DIR = r'D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\PersistentDataPath\Log'


def main():
    marker = sys.argv[1] if len(sys.argv) > 1 else 'AZU_WM::'
    tail = int(sys.argv[2]) if len(sys.argv) > 2 else 4 * 1024 * 1024
    files = glob.glob(os.path.join(LOG_DIR, 'MJLog_*.log'))
    if not files:
        print('ERR|no_log')
        return 1
    path = max(files, key=os.path.getmtime)
    size = os.path.getsize(path)
    start = max(0, size - tail)
    with open(path, 'rb') as f:
        f.seek(start)
        blob = f.read()
    text = blob.decode('utf-8', 'replace')
    lines = [ln for ln in text.splitlines() if marker in ln]
    print('LOG|%s|size=%d|tail_from=%d' % (os.path.basename(path), size, start))
    print('HITS=%d' % len(lines))
    for ln in lines[-40:]:
        print(ln[:600])
    return 0


if __name__ == '__main__':
    sys.exit(main())
