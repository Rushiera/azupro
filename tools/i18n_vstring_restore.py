"""vstring 池一键还原（备份 -> 目标），带哈希复核。

用法：py-run workspace:azupro/raw/azupro/tools/i18n_vstring_restore.py [--apply]
默认 dry：只比哈希。--apply：备份覆盖目标（游戏在跑即拒）。
"""
import hashlib
import os
import shutil
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

LOCAL = r'D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res\raw_base_package\sgxxa7se87k97fk2wumbma.r'
BACKUP = r'D:\Mau\WorkSpace\azupro\raw\azupro\vendor-backup\vstring_pool\sgxxa7se87k97fk2wumbma.r'


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for chunk in iter(lambda: f.read(4 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def game_running():
    try:
        out = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq AzurPromiliaJP.exe'],
                             capture_output=True, text=True, timeout=15)
        return 'AzurPromiliaJP.exe' in (out.stdout or '')
    except Exception:
        return False


def main():
    a, b = sha(BACKUP), sha(LOCAL)
    print('backup|%s|%d' % (a, os.path.getsize(BACKUP)))
    print('local |%s|%d' % (b, os.path.getsize(LOCAL)))
    print('same=%s' % (a == b))
    if '--apply' not in sys.argv:
        print('DRY-RUN|no_write')
        return 0
    if game_running():
        print('REFUSED|game_running')
        return 2
    shutil.copy2(BACKUP, LOCAL)
    c = sha(LOCAL)
    print('restored|%s|%d|ok=%s' % (c, os.path.getsize(LOCAL), c == a))
    return 0 if c == a else 1


if __name__ == '__main__':
    sys.exit(main())
