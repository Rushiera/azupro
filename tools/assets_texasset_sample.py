"""抽两份 resources.assets 里指定 TextAsset 的内容样本 + appConfig 键级 diff（只读）。

用法：py-run assets_texasset_sample.py [名字...]（缺省 builtInLangString,ja）
"""
import json
import os
import re
import sys

import UnityPy

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

UnityPy.config.FALLBACK_UNITY_VERSION = '2022.3.62f3'
LOCAL = r'D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\resources.assets'
PATCH = r'D:\Mau\WorkSpace\azupro\raw\azupro\raw\external\zhcn_patch_r3_3219598\payload\jp_game\resources.assets'


def get(path, names):
    env = UnityPy.load(path)
    out = {}
    for o in env.objects:
        if o.type.name != 'TextAsset':
            continue
        d = o.read()
        if d.m_Name in names or 'appConfig' == d.m_Name:
            s = d.m_Script if isinstance(d.m_Script, str) else bytes(d.m_Script).decode('utf-8', 'replace')
            out[d.m_Name] = s
    return out


def main():
    names = sys.argv[1:] or ['builtInLangString', 'ja']
    a = get(LOCAL, set(names))
    b = get(PATCH, set(names))
    for n in names:
        print('\n===== %s =====' % n)
        for label, d in (('local', a), ('patch', b)):
            s = d.get(n, '')
            print('  %-5s len=%d  head=%r' % (label, len(s), s[:160]))
        # 前 5 行逐行对比
        la = a.get(n, '').splitlines()[:5]
        lb = b.get(n, '').splitlines()[:5]
        for i in range(max(len(la), len(lb))):
            x = la[i] if i < len(la) else '<无>'
            y = lb[i] if i < len(lb) else '<无>'
            print('    L%d  local=%r\n         patch=%r' % (i + 1, x[:100], y[:100]))

    # appConfig 键级 diff
    print('\n===== appConfig 键级 diff =====')
    for label, d in (('local', a), ('patch', b)):
        try:
            j = json.loads(d.get('appConfig', '{}'))
        except Exception as exc:  # noqa: BLE001
            print('  %s 解析失败 %s' % (label, exc))
            continue
        globals()[label] = j
    ja, jb = globals().get('local', {}), globals().get('patch', {})
    keys = sorted(set(ja) | set(jb))
    for k in keys:
        if ja.get(k) != jb.get(k):
            print('  %-28s local=%r  patch=%r' % (k, ja.get(k), jb.get(k)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
