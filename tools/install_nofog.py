"""反虚化包安装 / 回滚（幂等）。

判据：
  - 游戏进程在跑 → 拒绝（文件被占用 / 会污染他人轮次）
  - 每个目标文件：原版先备份到 vendor-backup/nofog_3219598/<相对路径>，备份哈希必须等于目标当前哈希
  - 写入走 临时文件 → 校验 → 原子替换 → 再校验（等于 payload 哈希）
  - 目标不存在（如 _Data/.res/.../BundleFiles 缓存目录尚未生成）→ 跳过并报告，不新建目录

用法：
  python install_nofog.py --dry                 只检查，不写
  python install_nofog.py --apply               安装
  python install_nofog.py --restore             从备份还原
"""
import argparse
import hashlib
import os
import shutil
import subprocess
import sys

GAME = r'D:\SteamLibrary\Game\YostarGames\AZUPRO_JP'
DATA = 'AzurPromiliaJP_Data'
PAYLOAD = r'D:\Mau\WorkSpace\azupro\raw\azupro\raw\external\nofog_jp_3219598\安装\AzurPromiliaJP_Data'
BACKUP = r'D:\Mau\WorkSpace\azupro\raw\azupro\vendor-backup\nofog_3219598'
FILES = [
    r'StreamingAssets\.res\default_package\6ffhq8vxxcxhajv2smenba.r',
    r'StreamingAssets\.res\default_package\f4izs5z5g3dowxewfbsww.r',
    r'StreamingAssets\.res\default_package\vrvljtvqpritdz11tc6eg.r',
    r'.res\default_package\BundleFiles\vcnqp22wy61m2n1z1kyxrg.r',
]


def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def game_running():
    out = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq AzurPromiliaJP.exe', '/NH'],
                         capture_output=True, text=True, errors='ignore').stdout
    return 'AzurPromiliaJP.exe' in out


def install_one(rel, apply):
    src = os.path.join(PAYLOAD, rel)
    dst = os.path.join(GAME, DATA, rel)
    bak = os.path.join(BACKUP, rel)
    if not os.path.isfile(src):
        return 'PAYLOAD_MISSING', rel, ''
    if not os.path.isfile(dst):
        return 'TARGET_MISSING', rel, ''
    h_dst = sha256(dst)
    h_src = sha256(src)
    if h_dst == h_src:
        return 'ALREADY', rel, h_dst[:16]
    if os.path.isfile(bak):
        if sha256(bak) != h_dst and sha256(bak) != h_src:
            return 'BACKUP_CONFLICT', rel, ''
    elif apply:
        os.makedirs(os.path.dirname(bak), exist_ok=True)
        shutil.copy2(dst, bak)
        if sha256(bak) != h_dst:
            return 'BACKUP_FAILED', rel, ''
    if not apply:
        return 'WOULD_APPLY', rel, h_dst[:16]
    tmp = dst + '.nofog-stage'
    shutil.copy2(src, tmp)
    if sha256(tmp) != h_src:
        os.remove(tmp)
        return 'STAGE_VERIFY_FAILED', rel, ''
    os.replace(tmp, dst)
    ok = sha256(dst) == h_src
    return ('APPLIED' if ok else 'WRITE_VERIFY_FAILED'), rel, h_src[:16]


def restore_one(rel):
    dst = os.path.join(GAME, DATA, rel)
    bak = os.path.join(BACKUP, rel)
    if not os.path.isfile(bak):
        return 'NO_BACKUP', rel, ''
    if not os.path.isfile(dst):
        return 'TARGET_MISSING', rel, ''
    if sha256(dst) == sha256(bak):
        return 'ALREADY', rel, ''
    tmp = dst + '.nofog-restore'
    shutil.copy2(bak, tmp)
    os.replace(tmp, dst)
    return ('RESTORED' if sha256(dst) == sha256(bak) else 'RESTORE_VERIFY_FAILED'), rel, ''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry', action='store_true')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--restore', action='store_true')
    a = ap.parse_args()
    if not (a.dry or a.apply or a.restore):
        print('需要 --dry / --apply / --restore 之一')
        return 2
    if game_running():
        print('REFUSE|GAME_RUNNING —— 游戏进程在跑，先完全退出（含托盘）再来')
        return 3
    tally = {}
    for rel in FILES:
        st, r, extra = restore_one(rel) if a.restore else install_one(rel, a.apply)
        tally[st] = tally.get(st, 0) + 1
        print('%-22s %s %s' % (st, extra, r))
    print('=== %s' % (' '.join('%s=%d' % kv for kv in sorted(tally.items()))))
    return 0 if not any(k.endswith('FAILED') or k.endswith('CONFLICT') for k in tally) else 1


if __name__ == '__main__':
    sys.exit(main())
