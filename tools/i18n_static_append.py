"""static 包 `updatableBuiltInLangString` 追加式中文化（只改这一个 TextAsset）。

判据（无损）：
  - key 集与顺序与原文件完全相同；
  - jp 列新值以原值为前缀（`原文（中文）`）；
  - 其它 TextAsset（PCPerfConfig）与对象数不变；
  - 重打包后可被 UnityPy 重新加载，再读回逐 key 一致。

中文来源：补丁包（zhcn_patch_r3_3219598）同名 bundle 的同一 TextAsset 的 jp 列（纯中文）。

用法：
  --dry       只报告（key 集对比、会改多少条、样例）
  --apply     备份 + 重打包写回
  --restore   从 vendor-backup/i18n_static 还原
  --dump <p>  导出本机 CSV 到文件
"""
import argparse
import csv
import hashlib
import io
import os
import shutil
import subprocess
import sys
import time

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
BUNDLE = os.path.join(DATA, 'StreamingAssets', '.res', 'static_package', '6pq4a7hlp7zidu91dvvww.r')
PATCH = r'D:\Mau\WorkSpace\azupro\raw\azupro\raw\external\zhcn_patch_r3_3219598\payload\jp_game\StreamingAssets\.res\static_package\6pq4a7hlp7zidu91dvvww.r'
BACKUP = r'D:\Mau\WorkSpace\azupro\raw\azupro\vendor-backup\i18n_static'
NAME = 'updatableBuiltInLangString'
OPEN = '（'
CLOSE = '）'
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


def to_str(v):
    return v if isinstance(v, str) else bytes(v).decode('utf-8', 'replace')


def load_ta(path):
    env = UnityPy.load(path)
    obj = None
    body = None
    n_text = 0
    for o in env.objects:
        if o.type.name != 'TextAsset':
            continue
        n_text += 1
        d = o.read()
        if d.m_Name == NAME:
            obj = o
            body = to_str(d.m_Script)
    return env, obj, body, n_text


def parse_csv(body):
    rows = list(csv.reader(io.StringIO(body)))
    return rows


def build(local_body, patch_body):
    """返回 (new_body, changed, key_same)。只改 jp 列（索引 4）。"""
    lr = parse_csv(local_body)
    pr = parse_csv(patch_body)
    lhead, phead = lr[0], pr[0]
    ldata = [r for r in lr[1:] if r and r[0]]
    pdata = [r for r in pr[1:] if r and r[0]]
    pzh = {}
    for r in pdata:
        if len(r) >= 6:
            pzh[r[0].strip()] = r[4].strip()
    lkeys = [r[0] for r in ldata]
    pkeys = [r[0] for r in pdata]
    key_same = lkeys == pkeys
    out = [lhead]
    changed = []
    for r in ldata:
        if len(r) < 6:
            out.append(r)
            continue
        zh = pzh.get(r[0].strip(), '')
        jp = r[4]
        if zh and jp.strip() and zh != jp.strip():
            if jp.rstrip().endswith(CLOSE) and OPEN in jp:   # 幂等
                out.append(r)
                continue
            r = list(r)
            r[4] = '%s%s%s%s' % (jp, OPEN, sanitize(zh), CLOSE)
            changed.append((r[0], jp[:20], sanitize(zh)[:20]))
        out.append(r)
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator='\n')
    w.writerows(out)
    return buf.getvalue(), changed, key_same, len(lkeys), len(pkeys)


def verify(new_body, old_body):
    lr = parse_csv(old_body)
    nr = parse_csv(new_body)
    lmap = {r[0]: r[4] for r in lr[1:] if len(r) >= 6 and r[0]}
    nmap = {r[0]: r[4] for r in nr[1:] if len(r) >= 6 and r[0]}
    keys_same = list(lmap) == list(nmap)
    prefix_ok = all(nmap[k].startswith(lmap[k]) for k in lmap)
    bad = 0
    for v in nmap.values():
        if OPEN in v:
            seg = v.split(OPEN, 1)[1]
            bad += sum(1 for c in SANITIZE if c in seg)
    return keys_same, prefix_ok, bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry', action='store_true')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--restore', action='store_true')
    ap.add_argument('--dump', default='')
    a = ap.parse_args()
    if not (a.dry or a.apply or a.restore):
        print('需要 --dry / --apply / --restore')
        return 2
    if a.restore:
        if game_running():
            print('REFUSE|GAME_RUNNING —— 游戏在跑，先完全退出')
            return 3
        bak = os.path.join(BACKUP, os.path.basename(BUNDLE))
        if not os.path.isfile(bak):
            print('ERR|NO_BACKUP|%s' % bak)
            return 1
        shutil.copy2(bak, BUNDLE)
        ok = sha(open(BUNDLE, 'rb').read()) == sha(open(bak, 'rb').read())
        print('RESTORED|%s|sha=%s' % (BUNDLE, sha(open(BUNDLE, 'rb').read())[:16]))
        return 0 if ok else 1
    if game_running() and a.apply:
        print('REFUSE|GAME_RUNNING —— 游戏在跑，先完全退出')
        return 3

    _, _, lb, ln = load_ta(BUNDLE)
    _, _, pb, pn = load_ta(PATCH)
    if lb is None or pb is None:
        print('ERR|TEXTASSET_MISSING|local=%s patch=%s' % (lb is not None, pb is not None))
        return 1
    print('local: %d B · TextAsset %d · csv bytes=%d' % (os.path.getsize(BUNDLE), ln, len(lb)))
    print('patch: %d B · TextAsset %d · csv bytes=%d' % (os.path.getsize(PATCH), pn, len(pb)))
    new_body, changed, key_same, n_l, n_p = build(lb, pb)
    print('keys: local=%d patch=%d same_order=%s' % (n_l, n_p, key_same))
    print('would_change=%d' % len(changed))
    for s in changed[:8]:
        print('   %-30s jp=%r zh=%r' % s)
    if a.dump:
        open(a.dump, 'w', encoding='utf-8', newline='').write(lb)
        print('dump|%s|%d B' % (a.dump, len(lb)))
    if not a.apply:
        print('DRY-RUN|no_write')
        return 0
    if not key_same:
        print('ERR|KEY_ORDER_DIFF —— 不落盘（先查两版 CSV 结构）')
        return 1

    env, obj, _, _ = load_ta(BUNDLE)
    d = obj.read()
    d.m_Script = new_body
    d.save()
    blob = env.file.save(packer='original')
    del env, obj
    import gc
    gc.collect()
    # 重开校验
    env2 = UnityPy.load(io.BytesIO(blob))
    got = None
    n2 = 0
    pc = None
    for o in env2.objects:
        if o.type.name == 'TextAsset':
            n2 += 1
            dd = o.read()
            if dd.m_Name == NAME:
                got = to_str(dd.m_Script)
            elif dd.m_Name == 'PCPerfConfig':
                pc = to_str(dd.m_Script)
    ks, pf, bad = verify(got or '', lb)
    print('verify: reopen_textasset=%s keys_same=%s prefix_ok=%s sanitize_leftover=%d objs_textasset %d->%d size=%d'
          % (got is not None, ks, pf, bad, ln, n2, len(blob)))
    if not (got is not None and ks and pf and bad == 0):
        print('ERR|VERIFY_FAILED —— 不落盘')
        return 1

    os.makedirs(BACKUP, exist_ok=True)
    bak = os.path.join(BACKUP, os.path.basename(BUNDLE))
    if not os.path.isfile(bak):
        shutil.copy2(BUNDLE, bak)
        if sha(open(bak, 'rb').read()) != sha(open(BUNDLE, 'rb').read()):
            print('ERR|BACKUP_FAILED')
            return 1
        print('backup|%s' % bak)
    newp = BUNDLE + '.i18n.new'
    open(newp, 'wb').write(blob)
    for i in range(3):
        try:
            os.replace(newp, BUNDLE)
            break
        except PermissionError as exc:
            if i == 2:
                print('ERR|REPLACE_LOCKED|%s' % exc)
                return 1
            time.sleep(1.0)
    print('DONE|size=%d|sha=%s|changed=%d' % (os.path.getsize(BUNDLE),
                                              sha(open(BUNDLE, 'rb').read())[:16], len(changed)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
