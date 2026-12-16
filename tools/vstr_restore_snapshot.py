"""把 vstring 池恢复成指定快照（游戏在跑即拒），并留一份「恢复前现状」用于诊断。

用法：py-run workspace:azupro/raw/azupro/tools/vstr_restore_snapshot.py <快照路径>
判据：恢复后 size == 快照 size；写前把现状另存到 vendor-backup/vstring_pool/broken_<ts>.r
"""
import os
import shutil
import subprocess
import sys
import time

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

CUR = r'D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res\raw_base_package\sgxxa7se87k97fk2wumbma.r'
SNAP_DIR = r'D:\Mau\WorkSpace\azupro\raw\azupro\vendor-backup\vstring_pool'


def game_running():
    try:
        out = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq AzurPromiliaJP.exe'],
                             capture_output=True, text=True, timeout=15)
        return 'AzurPromiliaJP.exe' in (out.stdout or '')
    except Exception:
        return False


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    snap = sys.argv[1]
    if not os.path.exists(snap):
        print('MISSING|%s' % snap)
        return 1
    if game_running():
        print('REFUSED|game_running')
        return 2
    os.makedirs(SNAP_DIR, exist_ok=True)
    keep = os.path.join(SNAP_DIR, 'broken_%s.r' % time.strftime('%Y%m%d_%H%M%S'))
    shutil.copy2(CUR, keep)
    print('kept_broken|%s|%d' % (keep, os.path.getsize(keep)))
    shutil.copy2(snap, CUR)
    print('restored|%s|cur_size=%d|snap_size=%d'
          % (snap, os.path.getsize(CUR), os.path.getsize(snap)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
