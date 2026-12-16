# -*- coding: utf-8 -*-
"""assets 侧形态反转：`日文（中文）` → `中文（日文）`（`ja` + `builtInLangString` 的 jp 列）。

判据用**备份锚定**，不用括号形态猜：
  对同一 key，`bak` = `vendor-backup/i18n_append/resources.assets.orig` 里的原日文整串。
  只有 `cur == bak + '（' + 中段 + '）'` 才算「我们追加过的条目」——`bak` 当前缀锚，
  中文段里自带全角括号（如「该帐号…（不影响通行证下的其他游戏）…」）也不会切错位置。
  幂等：第二次跑时 `cur` 已是「中文（日文）」，不再以 `bak + '（'` 开头 → 跳过。

为什么不用 `rfind('（')`：2026-12-10 实测 `UC_delete_account_message` 的中文段内含
`（不影响通行证下的其他游戏）`，rfind 切在嵌套括号上 → 反转结果语义错乱（已拦下、未落盘）。

用法：
  py-run i18n_assets_flip.py --dry                 # 只报告
  py-run i18n_assets_flip.py --apply               # 快照 + 写回（游戏在跑即拒）
  py-run i18n_assets_flip.py --apply --only ja     # 只 ja

边界：只改两个 TextAsset；不换字体、不碰 bundle、不改 `appConfig`、长度逐行不变。
"""
import argparse
import os
import shutil
import sys
import time

sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\raw\azupro\tools')
from i18n_append_zh import (ASSETS, BACKUP, CLOSE, OPEN, game_running,  # noqa: E402
                            parse_ja, sha, texts)

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

SNAP = r'D:\Mau\WorkSpace\azupro\raw\azupro\vendor-backup\i18n_flip'
BAK_ASSETS = os.path.join(BACKUP, 'resources.assets.orig')


def bak_maps():
    """备份里的 ja 键值表 + CSV 的 jp 列（= 追加前的原日文）。"""
    raw = open(BAK_ASSETS, 'rb').read()
    got, _ = texts(raw, {'ja', 'builtInLangString'})
    ja = {k.strip(): v for kind, k, v, _ in parse_ja(got['ja']) if kind == 'kv'}
    csv = {}
    for i, line in enumerate(got['builtInLangString'].split('\n')):
        if i == 0:
            continue
        p = line.rstrip('\r').split(',')
        if len(p) >= 6:
            csv[p[0].strip()] = p[4]
    return ja, csv


def flip_one(cur, bak):
    """`bak（中文）` → `中文（bak）`；不匹配返回 None（含幂等跳过）。"""
    if not cur or not bak:
        return None
    head = bak + OPEN
    if not cur.startswith(head) or not cur.endswith(CLOSE):
        return None
    mid = cur[len(head):-1]
    if not mid:
        return None
    return mid + OPEN + bak + CLOSE


def flip_ja(s, bak_ja):
    rows = parse_ja(s)
    lines, changed = [], []
    for kind, k, v, raw in rows:
        if kind != 'kv':
            lines.append(raw)
            continue
        nv = flip_one(v, bak_ja.get(k.strip(), ''))
        if nv is None:
            lines.append(raw)
            continue
        changed.append((k.strip(), v, nv))
        lines.append('%s=%s' % (k, nv))
    return '\n'.join(lines), changed


def flip_csv(s, bak_csv):
    lines = s.split('\n')
    out, changed = [], []
    for i, raw in enumerate(lines):
        line = raw.rstrip('\r')
        if i == 0 or not line.strip():
            out.append(line)
            continue
        parts = line.split(',')
        if len(parts) < 6:
            out.append(line)
            continue
        nv = flip_one(parts[4], bak_csv.get(parts[0].strip(), ''))
        if nv is None:
            out.append(line)
            continue
        changed.append((parts[0].strip(), parts[4], nv))
        parts[4] = nv
        out.append(','.join(parts))
    return '\n'.join(out), changed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry', action='store_true')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--only', default='both', choices=['ja', 'csv', 'both'])
    a = ap.parse_args()
    if not (a.dry or a.apply):
        print('需要 --dry / --apply')
        return 2
    if a.apply and game_running():
        print('REFUSE|GAME_RUNNING —— 游戏在跑，先完全退出')
        return 3
    if not os.path.isfile(BAK_ASSETS):
        print('ERR|NO_BAK|%s（没有原文整串做锚，无法无损反转）' % BAK_ASSETS)
        return 1
    raw = open(ASSETS, 'rb').read()
    print('cur|size=%d|sha=%s' % (len(raw), sha(raw)[:16]))
    print('bak|%s|size=%d' % (BAK_ASSETS, os.path.getsize(BAK_ASSETS)))
    cur, env = texts(raw, {'ja', 'builtInLangString', 'appConfig'})
    bak_ja, bak_csv = bak_maps()
    plan, stats = {}, {}
    if a.only in ('ja', 'both'):
        new_ja, ch_ja = flip_ja(cur['ja'], bak_ja)
        plan['ja'] = new_ja
        stats['ja'] = len(ch_ja)
        print('ja|bak_keys=%d|would_change=%d' % (len(bak_ja), len(ch_ja)))
        for k, old, new in ch_ja[:5]:
            print('   %s\n     old=%r\n     new=%r' % (k, old[:48], new[:48]))
    if a.only in ('csv', 'both'):
        new_csv, ch_csv = flip_csv(cur['builtInLangString'], bak_csv)
        plan['builtInLangString'] = new_csv
        stats['csv'] = len(ch_csv)
        print('csv|bak_keys=%d|would_change=%d' % (len(bak_csv), len(ch_csv)))
        for k, old, new in ch_csv[:5]:
            print('   %s jp=%r -> %r' % (k, old[:34], new[:34]))
    if not a.apply:
        print('DRY-RUN|no_write')
        return 0
    os.makedirs(SNAP, exist_ok=True)
    dst = os.path.join(SNAP, 'resources.assets.%s' % time.strftime('%Y%m%d-%H%M%S'))
    shutil.copy2(ASSETS, dst)
    print('SNAPSHOT=%s' % dst)
    for o in env.objects:
        if o.type.name != 'TextAsset':
            continue
        d = o.read()
        if d.m_Name in plan:
            d.m_Script = plan[d.m_Name]
            d.save()
    blob = env.file.save()
    ver, _ = texts(blob, {'ja', 'builtInLangString', 'appConfig'})
    # 校验三件：键集不变 · 每条 = 中文（原日文）且二次翻转能回到原值 · appConfig 未动
    new_ja = {k: v for kind, k, v, _ in parse_ja(ver['ja']) if kind == 'kv'}
    old_ja = {k: v for kind, k, v, _ in parse_ja(cur['ja']) if kind == 'kv'}
    keys_same = set(old_ja) == set(new_ja)
    dual_bad, leftover = 0, []
    for k, v in new_ja.items():
        o = old_ja.get(k)
        if v == o:
            continue
        bakv = bak_ja.get(k, '')
        if bakv and v == flip_one(o, bakv):
            continue                     # 期望形态：中文（原日文）
        if flip_one(v, bakv) is not None:
            dual_bad += 1
            if dual_bad <= 3:
                print('DUAL_BAD|%s|%r' % (k, v[:60]))
        else:
            leftover.append(k)
    app_same = sha(ver['appConfig'].encode('utf-8')) == sha(cur['appConfig'].encode('utf-8'))
    size_same = len(blob) == len(raw)
    print('verify|keys_same=%s|expected=%d|dual_bad=%d|leftover=%d|appConfig_same=%s|size_same=%s|size=%d'
          % (keys_same, stats.get('ja', 0) + stats.get('csv', 0) - dual_bad - len(leftover),
             dual_bad, len(leftover), app_same, size_same, len(blob)))
    if leftover:
        print('leftover_keys=%s' % leftover[:6])
    if not (keys_same and app_same and size_same) or dual_bad or leftover:
        print('ERR|VERIFY_FAILED —— 不落盘')
        return 1
    new_path = ASSETS + '.flip.new'
    open(new_path, 'wb').write(blob)
    for i in range(3):
        try:
            os.replace(new_path, ASSETS)
            break
        except PermissionError as exc:
            if i == 2:
                print('ERR|REPLACE_LOCKED|%s' % exc)
                return 1
            time.sleep(1.0)
    print('DONE|size=%d|sha=%s|ja=%d|csv=%d'
          % (os.path.getsize(ASSETS), sha(open(ASSETS, 'rb').read())[:16],
             stats.get('ja', 0), stats.get('csv', 0)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
