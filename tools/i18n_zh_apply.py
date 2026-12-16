"""抄汉化补丁的实现：把「日文那一列」换成中文（3060 视角）。

机制（判据来自 2026-12-05 对 zhcn_patch_r3 的实测）：
  - 补丁**没有改** appConfig 的 language / supportedLanguage（仍是 jp / ["jp"]）；
  - 它改的是 jp 这一列的内容：`builtInLangString`（CSV 的 jp 列）、`ja`（键值文本表）；
  - 再加 6 个 `d_assets_resourceslang_jp_ui_font_*` 图集（含简体字形）+ 1 个
    `static_package/6pq4a7hl…r`（`ui_staticpages` 里的 `updatableBuiltInLangString`）。
⇒ 我们不需要「切语言」，只需要「让 jp 这一列说中文」。且**保留我方 appConfig**（29 处 URL 重定向）。

用法：
  --dry       只报告（不写）
  --apply     备份 + 改 assets 两个 TextAsset + 覆盖 7 个 bundle
  --restore   从 vendor-backup/i18n_zh 还原
"""
import argparse
import hashlib
import io
import os
import shutil
import subprocess
import sys
import time

import UnityPy

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

UnityPy.config.FALLBACK_UNITY_VERSION = '2022.3.62f3'

GAME = r'D:\SteamLibrary\Game\YostarGames\AZUPRO_JP'
DATA = os.path.join(GAME, 'AzurPromiliaJP_Data')
ASSETS = os.path.join(DATA, 'resources.assets')
PATCH_ROOT = r'D:\Mau\WorkSpace\azupro\raw\azupro\raw\external\zhcn_patch_r3_3219598\payload\jp_game'
PATCH_ASSETS = os.path.join(PATCH_ROOT, 'resources.assets')
BACKUP = r'D:\Mau\WorkSpace\azupro\raw\azupro\vendor-backup\i18n_zh'

TEXT_ASSETS = ['builtInLangString', 'ja']
BUNDLES = [
    ('default_package', 'xlpsyuxnoz1cjmawi1wcxa.r'),
    ('default_package', 'e5e4oijae8zliat91bgbw.r'),
    ('default_package', 'awcxxitzquckttvmx0c5q.r'),
    ('default_package', 'hqqoy0ojvzpggukcf5m85w.r'),
    ('default_package', 'rpgxilrqhjgj9am5g799fa.r'),
    ('default_package', 'tqells6pca8ieju9qlbuw.r'),
    ('static_package', '6pq4a7hlp7zidu91dvvww.r'),
]


def sha(b):
    return hashlib.sha256(b).hexdigest()


def game_running():
    out = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq AzurPromiliaJP.exe', '/NH'],
                         capture_output=True, text=True, errors='ignore').stdout
    return 'AzurPromiliaJP.exe' in out


def texts_of(blob, names):
    env = UnityPy.load(io.BytesIO(blob))
    got = {}
    n_ta = 0
    for o in env.objects:
        if o.type.name != 'TextAsset':
            continue
        n_ta += 1
        d = o.read()
        if d.m_Name in names:
            s = d.m_Script
            got[d.m_Name] = s.encode('utf-8') if isinstance(s, str) else bytes(s)
    return got, n_ta, env


def swap_assets():
    raw = open(ASSETS, 'rb').read()
    pok = open(PATCH_ASSETS, 'rb').read()
    src, n_src, _ = texts_of(pok, set(TEXT_ASSETS))
    miss = [n for n in TEXT_ASSETS if n not in src]
    if miss:
        return 'PATCH_MISSING', '缺 %s' % miss
    cur, n_ta, env = texts_of(raw, set(TEXT_ASSETS) | {'appConfig'})
    app_sha0 = sha(cur['appConfig'])
    print('  assets: %d B · TextAsset %d · appConfig sha=%s' % (len(raw), n_ta, app_sha0[:16]))
    for n in TEXT_ASSETS:
        print('    %-18s local=%d B / patch=%d B' % (n, len(cur[n]), len(src[n])))
    todo = [n for n in TEXT_ASSETS if cur[n] != src[n]]
    if not todo:
        return 'ALREADY', '两个 TextAsset 已是补丁内容'
    # 改对象
    for o in env.objects:
        if o.type.name != 'TextAsset':
            continue
        d = o.read()
        if d.m_Name in todo:
            d.m_Script = src[d.m_Name].decode('utf-8')
            d.save()
    blob = env.file.save()
    # 内存重开校验
    ver, n2, _ = texts_of(blob, set(TEXT_ASSETS) | {'appConfig'})
    ok = all(ver[n] == src[n] for n in TEXT_ASSETS) and sha(ver['appConfig']) == app_sha0 and n2 == n_ta
    print('  verify: TextAsset %d→%d · 两个表=%s · appConfig 未变=%s'
          % (n_ta, n2, all(ver[n] == src[n] for n in TEXT_ASSETS), sha(ver['appConfig']) == app_sha0))
    if not ok:
        return 'VERIFY_FAILED', '重开校验不通过'
    # 备份 + 原子替换
    os.makedirs(BACKUP, exist_ok=True)
    bak = os.path.join(BACKUP, 'resources.assets.orig')
    if not os.path.isfile(bak):
        shutil.copy2(ASSETS, bak)
        if sha(open(bak, 'rb').read()) != sha(raw):
            return 'BACKUP_FAILED', bak
    new = ASSETS + '.i18n.new'
    open(new, 'wb').write(blob)
    for i in range(3):
        try:
            os.replace(new, ASSETS)
            break
        except PermissionError as exc:
            if i == 2:
                return 'REPLACE_LOCKED', str(exc)
            time.sleep(1.0)
    got = sha(open(ASSETS, 'rb').read())
    return ('APPLIED' if got == sha(blob) else 'WRITE_VERIFY_FAILED'), '%d B sha=%s' % (len(blob), got[:16])


def bundle_state(pkg, name, apply):
    src = os.path.join(PATCH_ROOT, 'StreamingAssets', '.res', pkg, name)
    dst = os.path.join(DATA, 'StreamingAssets', '.res', pkg, name)
    bak = os.path.join(BACKUP, 'bundles', pkg, name)
    if not os.path.isfile(src):
        return 'PATCH_MISSING', name
    if not os.path.isfile(dst):
        return 'TARGET_MISSING', name
    h_src, h_dst = sha(open(src, 'rb').read()), sha(open(dst, 'rb').read())
    if h_src == h_dst:
        return 'ALREADY', name
    if apply:
        os.makedirs(os.path.dirname(bak), exist_ok=True)
        if not os.path.isfile(bak):
            shutil.copy2(dst, bak)
            if sha(open(bak, 'rb').read()) != h_dst:
                return 'BACKUP_FAILED', name
        shutil.copy2(src, dst)
        return ('APPLIED' if sha(open(dst, 'rb').read()) == h_src else 'WRITE_VERIFY_FAILED'), name
    return 'WOULD_APPLY', name


def restore_all():
    tal = {}
    src = os.path.join(BACKUP, 'resources.assets.orig')
    if os.path.isfile(src):
        shutil.copy2(src, ASSETS)
        st = 'RESTORED' if sha(open(ASSETS, 'rb').read()) == sha(open(src, 'rb').read()) else 'RESTORE_FAILED'
    else:
        st = 'NO_BACKUP'
    tal[st] = tal.get(st, 0) + 1
    print('  %-14s resources.assets' % st)
    for pkg, name in BUNDLES:
        bak = os.path.join(BACKUP, 'bundles', pkg, name)
        dst = os.path.join(DATA, 'StreamingAssets', '.res', pkg, name)
        if not os.path.isfile(bak):
            tal['NO_BACKUP'] = tal.get('NO_BACKUP', 0) + 1
            print('  %-14s %s' % ('NO_BACKUP', name))
            continue
        shutil.copy2(bak, dst)
        st = 'RESTORED' if sha(open(dst, 'rb').read()) == sha(open(bak, 'rb').read()) else 'RESTORE_FAILED'
        tal[st] = tal.get(st, 0) + 1
        print('  %-14s %s' % (st, name))
    return tal


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry', action='store_true')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--restore', action='store_true')
    ap.add_argument('--text-only', action='store_true', help='只换两个 TextAsset，不动 6 字体 + static 包')
    a = ap.parse_args()
    if not (a.dry or a.apply or a.restore):
        print('需要 --dry / --apply / --restore')
        return 2
    if game_running():
        print('REFUSE|GAME_RUNNING —— 游戏在跑，先完全退出')
        return 3
    if a.restore:
        tal = restore_all()
        print('=== %s' % ' '.join('%s=%d' % kv for kv in sorted(tal.items())))
        return 0

    tal = {}
    if a.dry:
        st, extra = 'DRY', ''
        cur, n_ta, _ = texts_of(open(ASSETS, 'rb').read(), set(TEXT_ASSETS))
        src, _, _ = texts_of(open(PATCH_ASSETS, 'rb').read(), set(TEXT_ASSETS))
        print('assets: %d B · TextAsset %d' % (len(open(ASSETS, "rb").read()), n_ta))
        for n in TEXT_ASSETS:
            print('  %-18s local=%d/%s patch=%d/%s same=%s'
                  % (n, len(cur[n]), sha(cur[n])[:12], len(src[n]), sha(src[n])[:12], cur[n] == src[n]))
    else:
        st, extra = swap_assets()
    tal[st] = tal.get(st, 0) + 1
    print('  %-14s resources.assets  %s' % (st, extra))

    for pkg, name in ([] if a.text_only else BUNDLES):
        st, extra = bundle_state(pkg, name, a.apply)
        tal[st] = tal.get(st, 0) + 1
        print('  %-14s %s' % (st, name))
    print('=== %s' % ' '.join('%s=%d' % kv for kv in sorted(tal.items())))
    return 0 if not any(k.endswith('FAILED') or k.endswith('LOCKED') for k in tal) else 1


if __name__ == '__main__':
    sys.exit(main())
