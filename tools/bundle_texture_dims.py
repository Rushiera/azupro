"""字体图集尺寸对比：判断跨版本替换后「字形索引/图集布局」是否还匹配（只读）。

判据：同名图集 Texture2D 的宽高若在两版不同 ⇒ 图集页布局变了；任何**未替换**但引用该图集的
字体资产会索引错位 ⇒ 该字体渲染为空白（正是「大部分页面无文字」的形态）。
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

LOCAL = r'D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res'
PATCH = r'D:\Mau\WorkSpace\azupro\raw\azupro\raw\external\zhcn_patch_r3_3219598\payload\jp_game\StreamingAssets\.res'
PAIRS = [('default_package', 'xlpsyuxnoz1cjmawi1wcxa.r'), ('default_package', 'e5e4oijae8zliat91bgbw.r'),
         ('default_package', 'awcxxitzquckttvmx0c5q.r'), ('default_package', 'hqqoy0ojvzpggukcf5m85w.r'),
         ('default_package', 'rpgxilrqhjgj9am5g799fa.r'), ('default_package', 'tqells6pca8ieju9qlbuw.r'),
         ('static_package', '6pq4a7hlp7zidu91dvvww.r')]


def tex(path):
    env = UnityPy.load(path)
    out = []
    for o in env.objects:
        if o.type.name != 'Texture2D':
            continue
        try:
            d = o.read()
            out.append((d.m_Name, d.m_Width, d.m_Height, d.m_TextureFormat.name if hasattr(d.m_TextureFormat, 'name') else d.m_TextureFormat))
        except Exception:
            pass
    return out[:6]


def main():
    for pkg, name in PAIRS:
        print('\n== %s/%s' % (pkg, name))
        a = tex(os.path.join(LOCAL, pkg, name))
        b = tex(os.path.join(PATCH, pkg, name))
        for i in range(max(len(a), len(b))):
            x = a[i] if i < len(a) else ('-',)
            y = b[i] if i < len(b) else ('-',)
            mark = '' if x == y else '   <== 不同'
            print('   local=%-46s patch=%-46s%s' % (x, y, mark))
    return 0


if __name__ == '__main__':
    sys.exit(main())
