"""追加式中文化：**保留日文原文，在其后追加（中文）**——逐条改值，不动键、不动字体。

判据（可证明无损）：
  - 键集合与原文件**完全相同**（零增零删）；
  - 每条新值都以原值为**前缀**（`new.startswith(old)`）⇒ 原文一个字都没丢；
  - 字形缺失时最坏结果是括号里的中文画不出来，日文仍在（fail-safe）。

来源：中文值取自已解出的汉化补丁 assets（`zhcn_patch_r3`）的 `ja` / `builtInLangString`。

用法：
  --dry        只报告（改多少条、样例）
  --apply      备份 + 写回 resources.assets
  --restore    从 vendor-backup/i18n_append 还原
  --only ja          只改 ja（默认）
  --only both        同时改 builtInLangString 的 jp 列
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
ASSETS = os.path.join(GAME, 'AzurPromiliaJP_Data', 'resources.assets')
PATCH_ASSETS = r'D:\Mau\WorkSpace\azupro\raw\azupro\raw\external\zhcn_patch_r3_3219598\payload\jp_game\resources.assets'
BACKUP = r'D:\Mau\WorkSpace\azupro\raw\azupro\vendor-backup\i18n_append'

OPEN = '（'
CLOSE = '）'
# 原版 SDF 字体（sdf_a00/b00，各 3,260 字形）缺这三个字 → 用同义字替代，保证零缺字
SANITIZE = {'删': '移', '昵': '名', '確': '确'}


def sanitize(s):
    for a, b in SANITIZE.items():
        s = s.replace(a, b)
    return s


def sha(b):
    return hashlib.sha256(b).hexdigest()


def game_running():
    out = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq AzurPromiliaJP.exe', '/NH'],
                         capture_output=True, text=True, errors='ignore').stdout
    return 'AzurPromiliaJP.exe' in out


def texts(blob, names):
    env = UnityPy.load(io.BytesIO(blob))
    got = {}
    for o in env.objects:
        if o.type.name != 'TextAsset':
            continue
        d = o.read()
        if d.m_Name in names:
            s = d.m_Script
            got[d.m_Name] = s if isinstance(s, str) else bytes(s).decode('utf-8', 'replace')
    return got, env


def parse_ja(s):
    """返回 [(kind, key, value, raw)]；kind = kv / comment / blank。"""
    out = []
    for raw in s.split('\n'):
        line = raw.rstrip('\r')
        st = line.strip()
        if not st:
            out.append(('blank', '', '', line))
        elif st.startswith('//'):
            out.append(('comment', '', '', line))
        elif '=' in line:
            k, _, v = line.partition('=')
            out.append(('kv', k, v, line))
        else:
            out.append(('comment', '', '', line))
    return out


def build_ja(local, patch_zh):
    rows = parse_ja(local)
    changed = []
    lines = []
    for kind, k, v, raw in rows:
        if kind == 'kv':
            zh = patch_zh.get(k.strip(), '')
            if zh and zh.strip() and zh.strip() != v.strip() and v.strip():
                if v.rstrip().endswith(CLOSE) and OPEN in v:   # 幂等：已追加过就跳过
                    lines.append(raw)
                    continue
                nv = '%s%s%s%s' % (v, OPEN, sanitize(zh.strip()), CLOSE)
                changed.append((k.strip(), v[:24], sanitize(zh.strip())[:24]))
                lines.append('%s=%s' % (k, nv))
                continue
        lines.append(raw)
    return '\n'.join(lines), changed


def build_csv(local, patch_zh):
    """CSV：只把 jp 列（索引 4）改成 `原值（中文）`；其余列不动。"""
    lines = local.split('\n')
    changed = []
    out = []
    for i, raw in enumerate(lines):
        line = raw.rstrip('\r')
        if i == 0 or not line.strip():
            out.append(line)
            continue
        parts = line.split(',')
        if len(parts) < 6:
            out.append(line)
            continue
        zh = patch_zh.get(parts[0].strip(), '')
        jp = parts[4]
        if zh and zh.strip() and jp.strip() and zh.strip() != jp.strip():
            parts[4] = '%s%s%s%s' % (jp, OPEN, zh.strip(), CLOSE)
            changed.append((parts[0], jp[:20], zh.strip()[:20]))
        out.append(','.join(parts))
    return '\n'.join(out), changed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry', action='store_true')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--restore', action='store_true')
    ap.add_argument('--only', default='ja', choices=['ja', 'both'])
    a = ap.parse_args()
    if not (a.dry or a.apply or a.restore):
        print('需要 --dry / --apply / --restore')
        return 2
    if game_running() and (a.apply or a.restore):
        print('REFUSE|GAME_RUNNING —— 游戏在跑，先完全退出')
        return 3

    bak = os.path.join(BACKUP, 'resources.assets.orig')
    if a.restore:
        if not os.path.isfile(bak):
            print('ERR|NO_BACKUP|%s' % bak)
            return 1
        shutil.copy2(bak, ASSETS)
        ok = sha(open(ASSETS, 'rb').read()) == sha(open(bak, 'rb').read())
        print('RESTORED|%s|sha=%s' % (ASSETS, sha(open(ASSETS, 'rb').read())[:16]))
        return 0 if ok else 1

    raw = open(ASSETS, 'rb').read()
    print('orig|size=%d|sha=%s' % (len(raw), sha(raw)[:16]))
    cur, env = texts(raw, {'ja', 'builtInLangString', 'appConfig'})
    pat, _ = texts(open(PATCH_ASSETS, 'rb').read(), {'ja', 'builtInLangString'})

    zh_ja = {}
    for kind, k, v, _ in parse_ja(pat['ja']):
        if kind == 'kv':
            zh_ja[k.strip()] = v.strip()
    new_ja, ch_ja = build_ja(cur['ja'], zh_ja)
    print('ja|keys=%d|would_change=%d' % (sum(1 for x in parse_ja(cur['ja']) if x[0] == 'kv'), len(ch_ja)))
    for s in ch_ja[:5]:
        print('   key=%s\n     jp=%r\n     zh=%r' % s)

    plan = {'ja': new_ja}
    ch_csv = []
    if a.only == 'both':
        zh_csv = {}
        for line in pat['builtInLangString'].split('\n')[1:]:
            p = line.rstrip('\r').split(',')
            if len(p) >= 6:
                zh_csv[p[0].strip()] = p[4].strip()
        new_csv, ch_csv = build_csv(cur['builtInLangString'], zh_csv)
        plan['builtInLangString'] = new_csv
        print('csv|would_change=%d' % len(ch_csv))
        for s in ch_csv[:5]:
            print('   %s  jp=%r zh=%r' % s)

    if not a.apply:
        print('DRY-RUN|no_write|cmd=--apply')
        return 0

    # 备份
    os.makedirs(BACKUP, exist_ok=True)
    if not os.path.isfile(bak):
        shutil.copy2(ASSETS, bak)
        if sha(open(bak, 'rb').read()) != sha(raw):
            print('ERR|BACKUP_FAILED')
            return 1
        print('backup|%s' % bak)

    for o in env.objects:
        if o.type.name != 'TextAsset':
            continue
        d = o.read()
        if d.m_Name in plan:
            d.m_Script = plan[d.m_Name]
            d.save()
    blob = env.file.save()

    # 校验：键集相同 + 新值以原值为前缀
    ver, _ = texts(blob, {'ja', 'builtInLangString', 'appConfig'})
    old_ja = {k: v for kind, k, v, _ in parse_ja(cur['ja']) if kind == 'kv'}
    new_ja_map = {k: v for kind, k, v, _ in parse_ja(ver['ja']) if kind == 'kv'}
    same_keys = set(old_ja) == set(new_ja_map)
    prefix_ok = all(new_ja_map[k].startswith(old_ja[k]) for k in old_ja)
    app_same = sha(ver['appConfig'].encode('utf-8')) == sha(cur['appConfig'].encode('utf-8'))
    bad = 0
    for v in new_ja_map.values():
        if OPEN in v:
            seg = v.split(OPEN, 1)[1]
            bad += sum(1 for c in SANITIZE if c in seg)
    print('verify|keys_same=%s|prefix_ok=%s|appConfig_same=%s|sanitize_leftover=%d|size=%d'
          % (same_keys, prefix_ok, app_same, bad, len(blob)))
    if not (same_keys and prefix_ok and app_same) or bad:
        print('ERR|VERIFY_FAILED —— 不落盘')
        return 1

    new = ASSETS + '.append.new'
    open(new, 'wb').write(blob)
    for i in range(3):
        try:
            os.replace(new, ASSETS)
            break
        except PermissionError as exc:
            if i == 2:
                print('ERR|REPLACE_LOCKED|%s' % exc)
                return 1
            time.sleep(1.0)
    print('DONE|size=%d|sha=%s|ja_changed=%d|csv_changed=%d'
          % (os.path.getsize(ASSETS), sha(open(ASSETS, 'rb').read())[:16], len(ch_ja), len(ch_csv)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
