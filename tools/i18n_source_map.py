"""文本源反查（只读）：ja / builtInLangString / updatableBuiltInLangString / tables/*.json

用途：
  --scan              四源盘点：条目数、形态、日文/汉字计数、样本
  --find <句子>       在四源里反查一个页面句子，命中处即真源
  --dump-static       打印 static 包里 updatableBuiltInLangString 的解析结果（前 N 条）

判据来源：F/2026-12-09_i18n-append-not-visible §四-1（四源反查）。
"""
import argparse
import io
import json
import os
import re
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
STATIC_NAME = '6pq4a7hlp7zidu91dvvww.r'
STATIC_LOCAL = os.path.join(DATA, 'StreamingAssets', '.res', 'static_package', STATIC_NAME)
PATCH_ROOT = r'D:\Mau\WorkSpace\azupro\raw\azupro\raw\external\zhcn_patch_r3_3219598\payload\jp_game'
STATIC_PATCH = os.path.join(PATCH_ROOT, 'StreamingAssets', '.res', 'static_package', STATIC_NAME)
TABLES = r'D:\Mau\WorkSpace\azupro\raw\azupro\tables\Tables'

KANA = re.compile(r'[\u3040-\u30ff]')
HAN = re.compile(r'[\u4e00-\u9fff]')


def to_str(v):
    if isinstance(v, str):
        return v
    try:
        return bytes(v).decode('utf-8', 'replace')
    except Exception:
        return str(v)


def text_assets(path):
    env = UnityPy.load(path)
    out = {}
    types = {}
    for o in env.objects:
        types[o.type.name] = types.get(o.type.name, 0) + 1
        if o.type.name != 'TextAsset':
            continue
        d = o.read()
        out[d.m_Name] = to_str(d.m_Script)
    return out, types


def parse_ja(s):
    kv = []
    for raw in s.split('\n'):
        line = raw.rstrip('\r')
        st = line.strip()
        if st and not st.startswith('//') and '=' in line:
            k, _, v = line.partition('=')
            kv.append((k.strip(), v.strip()))
    return kv


def parse_csv(s):
    lines = [x.rstrip('\r') for x in s.split('\n') if x.strip()]
    if not lines:
        return [], []
    head = lines[0].split(',')
    rows = []
    for line in lines[1:]:
        p = line.split(',')
        if len(p) >= 6:
            rows.append(p)
    return head, rows


def guess_parse(s):
    """返回 (kind, items)：items = [(key, value)]。"""
    st = s.strip()
    if not st:
        return 'empty', []
    if st[0] in '[{':
        try:
            obj = json.loads(st)
            if isinstance(obj, dict):
                return 'json-dict', [(str(k), to_str(v)) for k, v in obj.items()]
            if isinstance(obj, list):
                pairs = []
                for i, it in enumerate(obj):
                    if isinstance(it, dict):
                        pairs.append((str(it.get('key') or it.get('Key') or it.get('id') or i),
                                      to_str(it.get('value') or it.get('Value') or it.get('text') or it)))
                    else:
                        pairs.append((str(i), to_str(it)))
                return 'json-list', pairs
        except Exception:
            pass
    lines = [x.rstrip('\r') for x in s.split('\n') if x.strip()]
    if all('=' in x for x in lines[:min(20, len(lines))]):
        return 'kv', [tuple(x.split('=', 1)) for x in lines]
    if all(',' in x for x in lines[:min(20, len(lines))]):
        return 'csv', [(x.split(',')[0], ','.join(x.split(',')[1:])) for x in lines]
    return 'raw', [(str(i), x) for i, x in enumerate(lines)]


def scan():
    print('=== 源 A · ja（resources.assets TextAsset）')
    ta, types = text_assets(ASSETS)
    ja = parse_ja(ta.get('ja', ''))
    print('  TextAsset 总数=%d  类型=%s' % (len(ta), types))
    print('  ja: bytes=%d kv=%d  含假名=%d' % (len(ta.get('ja', '')), len(ja),
                                              sum(1 for _, v in ja if KANA.search(v))))
    for k, v in ja[:6]:
        print('    %-40s %s' % (k, v[:60]))
    print('  builtInLangString: bytes=%d' % len(ta.get('builtInLangString', '')))
    head, rows = parse_csv(ta.get('builtInLangString', ''))
    print('    header=%s rows=%d' % (head, len(rows)))
    for p in rows[:5]:
        print('    %-34s jp=%s' % (p[0], p[4][:40] if len(p) > 4 else ''))

    print('\n=== 源 B · static 包 updatableBuiltInLangString')
    for label, p in (('local', STATIC_LOCAL), ('patch', STATIC_PATCH)):
        if not os.path.isfile(p):
            print('  %-5s MISSING %s' % (label, p))
            continue
        try:
            st_ta, st_types = text_assets(p)
        except Exception as exc:  # noqa: BLE001
            print('  %-5s FAIL %s: %s' % (label, type(exc).__name__, str(exc)[:100]))
            continue
        print('  %-5s %d B  types=%s  TextAsset=%d' % (label, os.path.getsize(p), st_types, len(st_ta)))
        for name, body in st_ta.items():
            kana = len(KANA.findall(body))
            han = len(HAN.findall(body))
            print('    TextAsset %-40s %7d B kana=%d han=%d' % (name, len(body), kana, han))
        body = st_ta.get('updatableBuiltInLangString', '')
        kind, items = guess_parse(body)
        if items:
            print('    -> parse=%s items=%d' % (kind, len(items)))
            for k, v in items[:8]:
                print('       %-36s %s' % (k, v[:70]))

    print('\n=== 源 C · tables/*.json（12 张含 text 的表）')
    names = sorted(os.listdir(TABLES))
    cand = [n for n in names if ('text' in n.lower() or 'lang' in n.lower())]
    for n in cand:
        p = os.path.join(TABLES, n)
        try:
            rows = json.load(open(p, encoding='utf-8'))
        except Exception as exc:  # noqa: BLE001
            print('  %-32s FAIL %s' % (n, exc))
            continue
        if not isinstance(rows, list) or not rows:
            print('  %-32s rows=%s' % (n, type(rows).__name__))
            continue
        keys = list(rows[0].keys()) if isinstance(rows[0], dict) else []
        text_keys = [k for k in keys if any(x in k.lower() for x in ('text', 'content', 'desc', 'name', 'word', 'value', 'str'))]
        kana_rows = 0
        sample = ''
        for r in rows[:200]:
            if not isinstance(r, dict):
                continue
            blob = ' '.join(to_str(r.get(k, '')) for k in text_keys)
            if KANA.search(blob):
                kana_rows += 1
                if not sample:
                    for k in text_keys:
                        if KANA.search(to_str(r.get(k, ''))):
                            sample = '%s=%s' % (k, to_str(r.get(k))[:50])
                            break
        print('  %-32s rows=%-6d keys=%s' % (n, len(rows), keys[:8]))
        if text_keys:
            print('       text_keys=%s  kana_in_first200=%d  sample=%s' % (text_keys[:6], kana_rows, sample))


def matrix(needles):
    """四源命中矩阵：每个句子 × 每个源。tables 扫全部 2264 张。"""
    ta, _ = text_assets(ASSETS)
    st_ta, _ = text_assets(STATIC_LOCAL)
    names = sorted(os.listdir(TABLES))
    table_txt = {}
    for n in names:
        p = os.path.join(TABLES, n)
        try:
            table_txt[n] = open(p, encoding='utf-8').read()
        except Exception:
            continue
    print('=== 四源命中矩阵（句子 × 源）')
    print('sources: A_ja=%d B_builtIn=%d C_static_updatable=%d D_tables=%d'
          % (len(ta.get('ja', '')), len(ta.get('builtInLangString', '')),
             len(st_ta.get('updatableBuiltInLangString', '')), len(table_txt)))
    for needle in needles:
        print('\n-- 句子 %r' % needle)
        res = {}
        for name in ('ja', 'builtInLangString'):
            body = ta.get(name, '')
            res[name] = needle in body
            if res[name]:
                idx = body.find(needle)
                print('   HIT  A/%-20s %s' % (name, body[max(0, idx - 30):idx + 50].replace('\n', ' ')[:90]))
        for name, body in st_ta.items():
            key = 'C/' + name
            res[key] = needle in body
            if res[key]:
                idx = body.find(needle)
                print('   HIT  %-22s %s' % (key, body[max(0, idx - 30):idx + 50].replace('\n', ' ')[:90]))
        thits = [n for n, body in table_txt.items() if needle in body]
        for n in thits[:3]:
            body = table_txt[n]
            idx = body.find(needle)
            print('   HIT  D/%-32s %s' % (n, body[max(0, idx - 40):idx + 60].replace('\n', ' ')[:110]))
        if len(thits) > 3:
            print('   HIT  D/... 共 %d 张表命中' % len(thits))
        srcs = [k for k, v in res.items() if v]
        if thits:
            srcs.append('D_tables[%d]' % len(thits))
        print('   => 命中源: %s' % (', '.join(srcs) if srcs else 'NONE'))
    print('\n=== 矩阵结束（命中源即该句真源候选）')


def dump_static(n=40, which='local'):
    p = STATIC_LOCAL if which == 'local' else STATIC_PATCH
    st_ta, st_types = text_assets(p)
    print('=== %s  %s  %d B types=%s' % (which, p, os.path.getsize(p), st_types))
    body = st_ta.get('updatableBuiltInLangString', '')
    kind, items = guess_parse(body)
    print('parse=%s items=%d bytes=%d' % (kind, len(items), len(body)))
    for k, v in items[:n]:
        print('%-40s %s' % (k, v[:90]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--scan', action='store_true')
    ap.add_argument('--find', default='')
    ap.add_argument('--find-file', default='')
    ap.add_argument('--dump-static', action='store_true')
    ap.add_argument('--which', default='local', choices=['local', 'patch'])
    ap.add_argument('--n', type=int, default=40)
    a = ap.parse_args()
    if a.scan:
        scan()
    if a.find or a.find_file:
        needles = [x for x in a.find.split('|') if x]
        if a.find_file:
            needles += [x.strip() for x in open(a.find_file, encoding='utf-8').read().split('\n') if x.strip()]
        matrix(needles)
    if a.dump_static:
        dump_static(a.n, a.which)
    if not (a.scan or a.find or a.dump_static):
        print('用 --scan / --find <句子> / --dump-static')
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
