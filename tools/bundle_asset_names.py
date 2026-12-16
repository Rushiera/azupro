"""7 个 bundle 的内部资源清单对比（local vs patch）：判断跨版本整包替换是否会断引用。

判据：同一 bundle 内 `files` 键集合/名称若与本地不同 ⇒ 客户端按名/GUID 引用会落空
⇒ 页面能加载但文字/资源绑不上（表现为整页无文字）。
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


def keys(path):
    env = UnityPy.load(path)
    ks = list(env.file.files.keys())
    # TMP / Font / Material 的对象名
    names = []
    for o in env.objects:
        t = o.type.name
        if t in ('Font', 'MonoBehaviour', 'Material', 'Texture2D'):
            try:
                nm = getattr(o.read(), 'm_Name', '')
                if nm and nm not in names:
                    names.append(nm)
            except Exception:
                pass
    return ks, names


def main():
    for pkg, name in PAIRS:
        lp, pp = os.path.join(LOCAL, pkg, name), os.path.join(PATCH, pkg, name)
        kl, nl = keys(lp)
        kp, np_ = keys(pp)
        same = set(kl) == set(kp)
        print('\n== %s/%s  容器键 local=%d patch=%d  同集合=%s' % (pkg, name, len(kl), len(kp), same))
        print('   local keys: %s' % kl[:6])
        print('   patch keys: %s' % kp[:6])
        if not same:
            print('   只在 local: %s' % sorted(set(kl) - set(kp))[:6])
            print('   只在 patch: %s' % sorted(set(kp) - set(kl))[:6])
        print('   local 具名对象: %s' % nl[:8])
        print('   patch 具名对象: %s' % np_[:8])
    return 0


if __name__ == '__main__':
    sys.exit(main())
