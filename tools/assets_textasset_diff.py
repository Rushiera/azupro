"""两份 resources.assets 的 TextAsset 面 diff（只读）：名字 + 内容哈希 + 长度。"""
import hashlib
import sys

import UnityPy

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

UnityPy.config.FALLBACK_UNITY_VERSION = '2022.3.62f3'

LOCAL = r'D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\resources.assets'
PATCH = r'D:\Mau\WorkSpace\azupro\raw\azupro\raw\external\zhcn_patch_r3_3219598\payload\jp_game\resources.assets'


def collect(path):
    env = UnityPy.load(path)
    out = {}
    for o in env.objects:
        if o.type.name != 'TextAsset':
            continue
        try:
            d = o.read()
            body = d.m_Script
            b = body.encode('utf-8', 'replace') if isinstance(body, str) else bytes(body)
            out[d.m_Name] = (len(b), hashlib.sha1(b).hexdigest()[:12])
        except Exception:
            pass
    return out


def main():
    a = collect(LOCAL)
    b = collect(PATCH)
    print('local TextAssets=%d  patch TextAssets=%d' % (len(a), len(b)))
    only_a = sorted(set(a) - set(b))
    only_b = sorted(set(b) - set(a))
    print('only_local=%s' % only_a[:20])
    print('only_patch=%s' % only_b[:20])
    diff = [(n, a[n], b[n]) for n in sorted(set(a) & set(b)) if a[n] != b[n]]
    print('changed=%d' % len(diff))
    for n, x, y in diff[:20]:
        print('  %-34s local=%s  patch=%s' % (n, x, y))
    return 0


if __name__ == '__main__':
    sys.exit(main())
