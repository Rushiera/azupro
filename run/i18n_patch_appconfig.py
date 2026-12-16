# -*- coding: utf-8 -*-
"""i18n_patch_appconfig.py — 把日服 resources.assets 的 appConfig 语言改为 cht（繁体中文）。

背景：`supportedLanguage:["jp"]` 是「怎么切都是日文」的直接原因；prefs 两条 key 已证无效。
做法：UnityPy 打开 48 MB 明文 resources.assets → 定位 TextAsset `appConfig`
      → 字符串级定向替换（只动 language 与 supportedLanguage 两个值，+2 字节）
      → 内存重打包 → 写 `.new` → 用 UnityPy 重开校验语义 → 原子替换。
改前备份当前态到 vendor-backup/resources.assets.before-lang.bak；`--restore` 一键还原。

用法：
  py-run workspace:azupro/raw/azupro/run/i18n_patch_appconfig.py                       # dry-run（只读）
  py-run workspace:azupro/raw/azupro/run/i18n_patch_appconfig.py --apply               # 执行（默认 cht）
  py-run workspace:azupro/raw/azupro/run/i18n_patch_appconfig.py --apply --lang chs    # 切简体
  py-run workspace:azupro/raw/azupro/run/i18n_patch_appconfig.py --restore             # 从备份还原
"""
import argparse
import hashlib
import io
import json
import os
import pathlib
import shutil
import sys
import time

import UnityPy

P = pathlib.Path(r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\resources.assets")
BAKDIR = pathlib.Path(r"D:\Mau\WorkSpace\azupro\raw\azupro\vendor-backup")
BAK = BAKDIR / "resources.assets.before-lang.bak"
NEW = P.with_suffix(".assets.new")

LANGS = ("chs", "cht", "en", "jp", "kr")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def find_appconfig(env):
    """返回 (object_reader, TextAsset 对象) —— name=appConfig 且内容含 platformAppSecret。"""
    n_ta = 0
    for obj in env.objects:
        if obj.type.name != "TextAsset":
            continue
        n_ta += 1
        d = obj.read()
        if d.m_Name == "appConfig" and "platformAppSecret" in d.m_Script:
            return obj, d, n_ta
    return None, None, n_ta


def diff_span(a, b):
    """首个差异偏移 + 尾部连续相同字节数（判断「整体平移」还是「多处改动」）。"""
    n = min(len(a), len(b))
    i = 0
    while i < n and a[i] == b[i]:
        i += 1
    j = 0
    while j < n - i and a[len(a) - 1 - j] == b[len(b) - 1 - j]:
        j += 1
    return i, j


def restore():
    if not BAK.exists():
        sys.exit("ERR|NO_BACKUP|%s" % BAK)
    cur = sha(P.read_bytes()) if P.exists() else "missing"
    shutil.copy2(BAK, P)
    print("RESTORED|%s|from=%s|before_sha=%s|after_sha=%s"
          % (P, BAK.name, cur[:16], sha(P.read_bytes())[:16]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--restore", action="store_true")
    ap.add_argument("--lang", default="cht", choices=LANGS, help="目标语言（默认 cht）")
    args = ap.parse_args()

    if args.restore:
        restore()
        return

    raw = P.read_bytes()
    raw_sha = sha(raw)
    print("orig|size=%d|sha=%s" % (len(raw), raw_sha[:16]))

    env = UnityPy.load(io.BytesIO(raw))   # bytes 加载：不持有磁盘句柄（否则 os.replace 会 WinError 32）
    obj, d, n_ta = find_appconfig(env)
    if obj is None:
        sys.exit("ERR|APPCONFIG_NOT_FOUND|textassets=%d" % n_ta)
    s = d.m_Script
    print("hit|path_id=%d|name=%r|chars=%d|textassets=%d|objects=%d"
          % (obj.path_id, d.m_Name, len(s), n_ta, len(env.objects)))

    j = json.loads(s)
    print("json|region=%r|language=%r|supportedLanguage=%r|appVersion=%r"
          % (j.get("region"), j.get("language"), j.get("supportedLanguage"), j.get("appVersion")))
    print("json_keys|%s" % ",".join(j.keys()))

    def walk(o, prefix=""):
        if isinstance(o, dict):
            for k, v in o.items():
                p = prefix + "." + k if prefix else str(k)
                if isinstance(v, (dict, list)):
                    walk(v, p)
                else:
                    lk = p.lower()
                    if "lang" in lk or "region" in lk or "i18n" in lk:
                        print("kv|%s=%r" % (p, v))
        elif isinstance(o, list):
            for idx, v in enumerate(o):
                walk(v, "%s[%d]" % (prefix, idx))

    walk(j)
    print("script|nonascii_chars=%d" % sum(1 for ch in s if ord(ch) > 127))

    if j.get("language") == args.lang and j.get("supportedLanguage") == [args.lang]:
        print("ALREADY|language=%s|supportedLanguage=[%s]|no_write" % (args.lang, args.lang))
        return

    cur_lang = j.get("language")
    sup = j.get("supportedLanguage") or []
    old1 = '"language":"%s"' % cur_lang
    new1 = '"language":"%s"' % args.lang
    old2 = '"supportedLanguage":["%s"]' % (sup[0] if sup else cur_lang)
    new2 = '"supportedLanguage":["%s"]' % args.lang
    for old in (old1, old2):
        n_anchor = s.count(old)
        print("anchor|%r hits=%d" % (old, n_anchor))
        if n_anchor != 1:
            sys.exit("ERR|ANCHOR_NOT_UNIQUE|%r hits=%d" % (old, n_anchor))
    s2 = s.replace(old1, new1).replace(old2, new2)
    print("plan|new_chars=%d|delta_chars=%+d" % (len(s2), len(s2) - len(s)))

    rt = env.file.save()  # 未修改 round-trip（判据：差异性质）
    i0, tail = diff_span(rt, raw)
    print("roundtrip|size=%d|delta=%+d|first_diff=%d|tail_same=%d"
          % (len(rt), len(rt) - len(raw), i0, tail))

    if not args.apply:
        print("DRY-RUN|no_write|cmd=--apply to patch")
        return

    # ① 备份当前态（已存在同 SHA 的备份则复用，不重复写）
    BAKDIR.mkdir(parents=True, exist_ok=True)
    bak_path = None
    for cand in sorted(BAKDIR.glob("resources.assets.before-lang*.bak")):
        if sha(cand.read_bytes()) == raw_sha:
            bak_path = cand
            print("backup|reuse|%s" % cand)
            break
    if bak_path is None:
        bak_path = BAKDIR / ("resources.assets.before-lang.%s.bak" % time.strftime("%Y%m%d-%H%M%S"))
        shutil.copy2(P, bak_path)
        print("backup|written|%s|sha=%s" % (bak_path, sha(bak_path.read_bytes())[:16]))
    if sha(bak_path.read_bytes()) != raw_sha:
        sys.exit("ERR|BACKUP_VERIFY_FAILED|path=%s" % bak_path)

    # ② 改对象 + 重打包
    d.m_Script = s2
    d.save()
    blob = env.file.save()
    print("patch|blob_size=%d|delta=%+d|sha=%s" % (len(blob), len(blob) - len(raw), sha(blob)[:16]))

    # ③ 写 .new + 内存重开校验（BytesIO：不占文件句柄）
    NEW.write_bytes(blob)
    env2 = UnityPy.load(io.BytesIO(blob))
    obj2, d2, n_ta2 = find_appconfig(env2)
    if obj2 is None:
        NEW.unlink(missing_ok=True)
        sys.exit("ERR|VERIFY_CANNOT_REOPEN|textassets=%d" % n_ta2)
    j2 = json.loads(d2.m_Script)
    ok = j2.get("language") == args.lang and j2.get("supportedLanguage") == [args.lang]
    print("verify|language=%r|supportedLanguage=%r|textassets=%d|ok=%s"
          % (j2.get("language"), j2.get("supportedLanguage"), n_ta2, ok))
    if not ok:
        NEW.unlink(missing_ok=True)
        sys.exit("ERR|VERIFY_SEMANTIC_FAILED")

    # ④ 原子替换（同卷 rename；瞬态锁重试 3 次）
    for attempt in range(3):
        try:
            os.replace(NEW, P)
            break
        except PermissionError as exc:
            if attempt == 2:
                sys.exit("ERR|REPLACE_LOCKED|%s" % exc)
            time.sleep(1.0)
    print("DONE|patched|size=%d|sha=%s|backup=%s"
          % (P.stat().st_size, sha(P.read_bytes())[:16], BAK.name))


if __name__ == "__main__":
    main()
