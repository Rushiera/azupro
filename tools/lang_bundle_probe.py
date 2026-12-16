"""语言包内容对比：汉化补丁版 vs 本机版（只读）。

判据：同路径同名 bundle，补丁版里出现汉字、本机版里出现假名 ⇒ 汉化包的做法是
「把 jp 语言包换成中文内容」，而不是改 appConfig 的 language。
"""
import os
import re
import sys
from collections import Counter

import UnityPy
import UnityPy.helpers.ArchiveStorageManager as ASM

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ASM.UNITY3D_SIGNATURE = b"#$manjuuunity*!@"
UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"
UnityPy.set_assetbundle_decrypt_key(b"z4l23bh5#35h&321")

LOCAL = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res"
PATCH = r"D:\Mau\WorkSpace\azupro\raw\azupro\raw\external\zhcn_patch_r3_3219598\payload\jp_game\StreamingAssets\.res"

PAIRS = [
    ("default_package", "xlpsyuxnoz1cjmawi1wcxa.r"),
    ("default_package", "e5e4oijae8zliat91bgbw.r"),
    ("default_package", "awcxxitzquckttvmx0c5q.r"),
    ("default_package", "hqqoy0ojvzpggukcf5m85w.r"),
    ("default_package", "rpgxilrqhjgj9am5g799fa.r"),
    ("default_package", "tqells6pca8ieju9qlbuw.r"),
    ("static_package", "6pq4a7hlp7zidu91dvvww.r"),
]
CJK = re.compile(r'[\u4e00-\u9fff]')
KANA = re.compile(r'[\u3040-\u30ff]')


def probe(path):
    env = UnityPy.load(path)
    c = Counter(o.type.name for o in env.objects)
    ab = ''
    texts = []
    fonts = []
    for o in env.objects:
        t = o.type.name
        if t == 'AssetBundle':
            try:
                ab = o.read().m_Name
            except Exception:
                pass
        elif t == 'TextAsset':
            try:
                d = o.read()
                texts.append((d.m_Name, d.m_Script))
            except Exception:
                pass
        elif t in ('Font', 'MonoBehaviour') and 'Font' in t:
            fonts.append(t)
    han = kana = 0
    sample = ''
    for name, body in texts:
        s = body if isinstance(body, str) else body.decode('utf-8', 'replace')
        han += len(CJK.findall(s))
        kana += len(KANA.findall(s))
        if not sample:
            hit = CJK.search(s) or KANA.search(s)
            if hit:
                sample = s[max(0, hit.start() - 10):hit.start() + 40].replace('\n', ' ')
    return dict(objects=len(env.objects), types=dict(c.most_common(6)), ab=ab,
                texts=[(n, len(b)) for n, b in texts][:6], han=han, kana=kana,
                sample=sample, fonts=fonts)


def main():
    for pkg, name in PAIRS:
        lp = os.path.join(LOCAL, pkg, name)
        pp = os.path.join(PATCH, pkg, name)
        print('\n== %s/%s' % (pkg, name))
        for label, p in (('local', lp), ('patch', pp)):
            if not os.path.isfile(p):
                print('  %-5s MISSING %s' % (label, p))
                continue
            try:
                r = probe(p)
            except Exception as exc:  # noqa: BLE001
                print('  %-5s FAIL %s: %s' % (label, type(exc).__name__, str(exc)[:80]))
                continue
            print('  %-5s %9d B  objs=%d  ab=%s' % (label, os.path.getsize(p), r['objects'], r['ab'][:40]))
            print('        han=%d kana=%d types=%s' % (r['han'], r['kana'], r['types']))
            print('        texts=%s' % (r['texts'],))
            if r['sample']:
                print('        sample=%s' % r['sample'][:60])
    return 0


if __name__ == '__main__':
    sys.exit(main())
