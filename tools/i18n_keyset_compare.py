"""只读：比较 assets 的 builtInLangString 与 static 包的 updatableBuiltInLangString 的 key 集。"""
import csv
import io
import os
import sys

import UnityPy
import UnityPy.helpers.ArchiveStorageManager as ASM

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

ASM.UNITY3D_SIGNATURE = b"#$manjuuunity*!@"
UnityPy.config.FALLBACK_UNITY_VERSION = '2022.3.62f3'
UnityPy.set_assetbundle_decrypt_key(b'z4l23bh5#35h&321')

GAME = r'D:\SteamLibrary\Game\YostarGames\AZUPRO_JP'
DATA = os.path.join(GAME, 'AzurPromiliaJP_Data')
ASSETS = os.path.join(DATA, 'resources.assets')
STATIC = os.path.join(DATA, 'StreamingAssets', '.res', 'static_package', '6pq4a7hlp7zidu91dvvww.r')


def ta_of(path, names):
    env = UnityPy.load(path)
    got = {}
    for o in env.objects:
        if o.type.name != 'TextAsset':
            continue
        d = o.read()
        if d.m_Name in names:
            v = d.m_Script
            got[d.m_Name] = v if isinstance(v, str) else bytes(v).decode('utf-8', 'replace')
    return got


def keys_of(csv_text):
    rows = list(csv.reader(io.StringIO(csv_text)))
    out = []
    for r in rows[1:]:
        if r and r[0].strip():
            out.append(r[0].strip().lstrip('\ufeff'))
    return out


a = ta_of(ASSETS, {'builtInLangString'})
s = ta_of(STATIC, {'updatableBuiltInLangString'})
ka = keys_of(a['builtInLangString'])
ks = keys_of(s['updatableBuiltInLangString'])
print('assets builtInLangString: rows=%d' % len(ka))
print('static updatableBuiltInLangString: rows=%d' % len(ks))
print('same_order=%s' % (ka == ks))
sa, ss = set(ka), set(ks)
print('intersection=%d  only_assets=%d  only_static=%d' % (len(sa & ss), len(sa - ss), len(ss - sa)))
print('only_assets=%s' % sorted(sa - ss)[:30])
print('only_static=%s' % sorted(ss - sa)[:30])
