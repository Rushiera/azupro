"""把指定 key 的串搬到「不跨 4 KB 块边界」的新位置（#167 修复）。

原理（2026-12-10 实测）：客户端 SimpleMemoryStream.ReadString 直接从块缓冲读 int32 len，
len 字段跨 4 KB 块边界时读到错误字节（size 0x66000021 > remaining）。
全库 1,611,952 个合法串里只有 7 个跨块（6 个原生 + key1504838 本次追加造成），
key1504838 = TDLangCommon「雾隐之森（霧隠れの森）」，打开大地图必读 → 必报错。

做法：原串复制到 content 末尾（必要时先 pad 到下一 4 KB 块头），
      offset 表项改指新位置，VStringWR.totalBytes 同步 +pad+4+len。

用法：
  py-run k242_vstr_move_key.py [--key 1504838]             # dry
  py-run k242_vstr_move_key.py [--key 1504838] --apply     # 写回（游戏在跑即拒）
"""
import os
import shutil
import struct
import sys
import time

sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\raw\azupro\tools')
from i18n_vstring_unappend import BASE, CUR, SNAP_DIR, VPool, game_running  # noqa: E402


def main():
    args = sys.argv[1:]
    apply = '--apply' in args
    key = 1504838
    if '--key' in args:
        key = int(args[args.index('--key') + 1])

    v = VPool(CUR)
    ob, sb, n = v.geom()
    h = v.hdr()
    w = v.vswr()
    wpos = h[1] + h[0] - BASE          # vswr 头在 plain 内起点
    if key < 0 or key >= n:
        print('BAD_KEY|%d' % key)
        return 2
    off = struct.unpack_from('<I', v.plain, ob + key * 4)[0]
    rel = off - BASE
    ln = struct.unpack_from('<I', v.plain, rel)[0]
    text = bytes(v.plain[rel + 4:rel + 4 + ln])
    print('key=%d|old_off=%d|mod4096=%d|len=%d|text=%r' % (key, off, off % 4096, ln, text.decode('utf-8', 'replace')))

    cur_plain = len(v.plain)
    pos_file = cur_plain + BASE
    mod = pos_file % 4096
    need = 4 + ln
    pad = 0
    if mod + need > 4096:
        pad = 4096 - mod
    print('append|at_file=%d|mod=%d|need=%d|pad=%d' % (pos_file, mod, need, pad))
    new_off = pos_file + pad
    print('new_off=%d|new_mod=%d|head_len_field=%d' % (new_off, new_off % 4096, ln))

    if not apply:
        print('DRY-RUN|no_write')
        return 0
    if game_running():
        print('REFUSED|game_running')
        return 2

    os.makedirs(SNAP_DIR, exist_ok=True)
    snap = os.path.join(SNAP_DIR, 'cur_%s.r' % time.strftime('%Y%m%d_%H%M%S'))
    shutil.copy2(CUR, snap)
    print('snapshot|%s' % snap)

    v.plain += b'\x00' * pad
    v.plain += struct.pack('<I', ln) + text
    struct.pack_into('<I', v.plain, ob + key * 4, new_off)
    struct.pack_into('<I', v.plain, wpos, w[0] + pad + need)
    v.write_back()

    fresh = VPool(CUR)
    got = fresh.read_key(key)
    ob2, _, _ = fresh.geom()
    off2 = struct.unpack_from('<I', fresh.plain, ob2 + key * 4)[0]
    print('verify|key=%d|off=%d|mod4096=%d|text=%r|ok=%s'
          % (key, off2, off2 % 4096, got, got == text.decode('utf-8', 'replace')))
    print('size|%d|totalBytes=%d' % (os.path.getsize(CUR), fresh.vswr()[0]))
    return 0 if got == text.decode('utf-8', 'replace') else 1


if __name__ == '__main__':
    sys.exit(main())
