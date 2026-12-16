"""枚举包内 TextAsset / MonoBehaviour 名字（UnityPy，只读，可分片、可按大小剪枝）。

用法：
  py-run workspace:azupro/raw/azupro/tools/enum_textassets.py --pkg default_package --out <tsv> \
        [--max-size 33554432] [--sort asc|desc] [--off N --limit M] [--log <log>]
输出每行：`<包文件>\t<AssetBundle名>\t<对象类型>\t<对象名>\t<字节>`
判据：能一次说清「文本资产都叫什么、在哪个包」。
"""
import os
import sys
import time

import UnityPy
import UnityPy.helpers.ArchiveStorageManager as ASM

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

ASM.UNITY3D_SIGNATURE = b"#$manjuuunity*!@"
UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"
UnityPy.set_assetbundle_decrypt_key(b"z4l23bh5#35h&321")

ROOT = r'D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res'


def main():
    args = sys.argv[1:]
    pkg = 'default_package'
    out = r'D:\Mau\WorkSpace\azupro\raw\azupro\tools\_textassets.tsv'
    log = r'D:\Mau\WorkSpace\azupro\raw\azupro\tools\_textassets.log'
    off = 0
    limit = 0
    max_size = 0
    min_size = 0
    order = 'asc'
    for i, a in enumerate(args):
        if a == '--pkg':
            pkg = args[i + 1]
        elif a == '--out':
            out = args[i + 1]
        elif a == '--log':
            log = args[i + 1]
        elif a == '--off':
            off = int(args[i + 1])
        elif a == '--limit':
            limit = int(args[i + 1])
        elif a == '--max-size':
            max_size = int(args[i + 1])
        elif a == '--min-size':
            min_size = int(args[i + 1])
        elif a == '--sort':
            order = args[i + 1]
    d = os.path.join(ROOT, pkg)
    items = []
    with os.scandir(d) as it:
        for e in it:
            if e.is_file() and e.name.endswith('.r'):
                sz = e.stat().st_size
                if max_size and sz > max_size:
                    continue
                if min_size and sz < min_size:
                    continue
                items.append((sz, e.name))
    items.sort(reverse=(order == 'desc'))
    part = items[off:off + limit] if limit else items[off:]
    lf = open(log, 'w', encoding='utf-8')

    def say(msg):
        print(msg)
        lf.write(msg + '\n')
        lf.flush()

    say('pkg=%s total=%d part=%d off=%d max_size=%d order=%s'
        % (pkg, len(items), len(part), off, max_size, order))
    lines = []
    errs = 0
    t0 = time.time()
    for n, (sz, name) in enumerate(part):
        p = os.path.join(d, name)
        try:
            env = UnityPy.load(p)
        except Exception:
            errs += 1
            continue
        ab = ''
        rows = []
        try:
            for o in env.objects:
                t = o.type.name
                if t == 'AssetBundle':
                    try:
                        ab = o.read().m_Name
                    except Exception:
                        pass
                    continue
                if t == 'TextAsset':
                    try:
                        obj = o.read()
                        nm = getattr(obj, 'm_Name', '')
                        sz2 = len(getattr(obj, 'm_Script', b'') or b'')
                        rows.append((t, nm, sz2))
                    except Exception:
                        rows.append((t, '?', -1))
        except Exception:
            errs += 1
        for t, nm, sz2 in rows:
            lines.append('%s\t%s\t%s\t%s\t%d' % (name, ab, t, nm, sz2))
        if (n + 1) % 50 == 0:
            with open(out, 'a', encoding='utf-8') as f:
                f.write('\n'.join(lines) + '\n')
            lines = []
            say('  ...%d/%d t=%.0fs errs=%d' % (n + 1, len(part), time.time() - t0, errs))
    if lines:
        with open(out, 'a', encoding='utf-8') as f:
            f.write('\n'.join(lines) + '\n')
    say('DONE part=%d errs=%d elapsed=%.0fs out=%s' % (len(part), errs, time.time() - t0, out))
    return 0


if __name__ == '__main__':
    sys.exit(main())
