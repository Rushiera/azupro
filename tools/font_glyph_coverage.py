"""字体字形覆盖核对：我们要追加的中文，现有字体到底有没有字形（只读）。

判据：某字体资产的字符表里若含我们要用的汉字 ⇒ 括号里的中文画得出来；
一个都不含 ⇒ 只会显示「（）」空括号（这就是「中文化后大面积空白」的同源病）。
"""
import os
import sys

import UnityPy
import UnityPy.helpers.ArchiveStorageManager as ASM

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

ASM.UNITY3D_SIGNATURE = b'#$manjuuunity*!@'
UnityPy.config.FALLBACK_UNITY_VERSION = '2022.3.62f3'
UnityPy.set_assetbundle_decrypt_key(b'z4l23bh5#35h&321')

GAME = r'D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data'
ASSETS = os.path.join(GAME, 'resources.assets')
PATCH_ASSETS = r'D:\Mau\WorkSpace\azupro\raw\azupro\raw\external\zhcn_patch_r3_3219598\payload\jp_game\resources.assets'
RES = os.path.join(GAME, 'StreamingAssets', '.res')
BUNDLES = [('default_package', 'xlpsyuxnoz1cjmawi1wcxa.r'), ('default_package', 'e5e4oijae8zliat91bgbw.r'),
           ('default_package', 'awcxxitzquckttvmx0c5q.r'), ('default_package', 'hqqoy0ojvzpggukcf5m85w.r'),
           ('default_package', 'rpgxilrqhjgj9am5g799fa.r'), ('default_package', 'tqells6pca8ieju9qlbuw.r'),
           ('static_package', '6pq4a7hlp7zidu91dvvww.r')]


def zh_chars():
    """从补丁 ja 表里取我们要追加的汉字集合。"""
    env = UnityPy.load(os.path.join(os.path.dirname(PATCH_ASSETS)))
    s = ''
    for o in env.objects:
        if o.type.name == 'TextAsset':
            d = o.read()
            if d.m_Name == 'ja':
                s = d.m_Script if isinstance(d.m_Script, str) else bytes(d.m_Script).decode('utf-8', 'replace')
                break
    cs = set(ch for ch in s if '\u4e00' <= ch <= '\u9fff')
    return cs


def walk(o, unis):
    try:
        d = o.read()
    except Exception:
        return
    if not hasattr(d, '__dict__'):
        return
    for k, v in getattr(d, '__dict__', {}).items():
        if 'Unicode' in k or 'unicode' in k:
            try:
                unis.add(int(v) & 0xFFFF)
            except Exception:
                pass
        if isinstance(v, list) and v and hasattr(v[0], '__dict__'):
            for it in v[:4000]:
                for kk, vv in getattr(it, '__dict__', {}).items():
                    if 'Unicode' in kk:
                        try:
                            unis.add(int(vv) & 0xFFFF)
                        except Exception:
                            pass


def main():
    need = zh_chars()
    print('需要汉字 %d 个（示例 %s）' % (len(need), ''.join(sorted(need))[:20]))
    codepoints = set(ord(c) for c in need)

    for src, label in ((RES, 'bundle'),):
        for pkg, name in BUNDLES:
            p = os.path.join(RES, pkg, name)
            env = UnityPy.load(p)
            for o in env.objects:
                if o.type.name not in ('MonoBehaviour', 'Font'):
                    continue
                unis = set()
                walk(o, unis)
                if not unis:
                    continue
                hit = len(codepoints & unis)
                nm = ''
                try:
                    nm = getattr(o.read(), 'm_Name', '')
                except Exception:
                    pass
                print('  %-46s %-28s glyphs=%-5d 命中汉字=%d/%d' % (name, nm[:26] or o.type.name, len(unis), hit, len(codepoints)))
    # 缺字定位：哪些汉字在 sdf_b00 里没有，落在哪些 key 上
    p = os.path.join(RES, 'static_package', '6pq4a7hlp7zidu91dvvww.r')
    env = UnityPy.load(p)
    best = set()
    for o in env.objects:
        if o.type.name != 'MonoBehaviour':
            continue
        unis = set()
        walk(o, unis)
        if len(unis) > len(best):
            best = unis
    missing = sorted(c for c in need if ord(c) not in best)
    print('\n缺字（%d）：%s' % (len(missing), ''.join(missing)))
    if missing:
        env2 = UnityPy.load(os.path.dirname(PATCH_ASSETS))
        s = ''
        for o in env2.objects:
            if o.type.name == 'TextAsset':
                d = o.read()
                if d.m_Name == 'ja':
                    s = d.m_Script if isinstance(d.m_Script, str) else bytes(d.m_Script).decode('utf-8', 'replace')
        for ln in s.split('\n'):
            if '=' in ln and any(c in ln for c in missing):
                k, _, v = ln.partition('=')
                print('   %-28s %s' % (k[:26], v[:40]))
    return 0


if __name__ == '__main__':
    sys.exit(main())
