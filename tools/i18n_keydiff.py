"""汉化补丁为什么「部分中文 + 大面积空白」：键集差集分析（只读）。

对比 Object: 我方原版 assets（vendor-backup 里的 orig） vs 补丁 assets
 - `ja`：`key=value` 行；统计 只在本地 / 只在补丁 / 两边都有
 - `builtInLangString`：CSV `key,chs,cht,en,jp,kr`；按第一列比对键集

判据：若「只在本地」的键数量可观 ⇒ 补丁来自更高版本，我们的页面查不到的键返回空
⇒ 界面大面积空白；且 `ja` 少键同时意味着文案丢失。
"""
import io
import sys

import UnityPy

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

UnityPy.config.FALLBACK_UNITY_VERSION = '2022.3.62f3'
LOCAL = r'D:\Mau\WorkSpace\azupro\raw\azupro\vendor-backup\i18n_zh\resources.assets.orig'
PATCH = r'D:\Mau\WorkSpace\azupro\raw\azupro\raw\external\zhcn_patch_r3_3219598\payload\jp_game\resources.assets'


def texts(path, names):
    env = UnityPy.load(io.BytesIO(open(path, 'rb').read()))
    out = {}
    for o in env.objects:
        if o.type.name != 'TextAsset':
            continue
        d = o.read()
        if d.m_Name in names:
            s = d.m_Script if isinstance(d.m_Script, str) else bytes(d.m_Script).decode('utf-8', 'replace')
            out[d.m_Name] = s
    return out


def kv(s):
    d = {}
    for ln in s.splitlines():
        ln = ln.strip()
        if not ln or ln.startswith('//'):
            continue
        if '=' in ln:
            k, _, v = ln.partition('=')
            d[k.strip()] = v.strip()
    return d


def csv_rows(s):
    lines = [ln for ln in s.splitlines() if ln.strip()]
    head = lines[0].lstrip('\ufeff')
    rows = {}
    for ln in lines[1:]:
        parts = ln.split(',')
        rows[parts[0]] = parts
    return head, rows


def main():
    a = texts(LOCAL, {'ja', 'builtInLangString'})
    b = texts(PATCH, {'ja', 'builtInLangString'})

    print('== ja（key=value） ==')
    ka, kb = kv(a['ja']), kv(b['ja'])
    only_a = sorted(set(ka) - set(kb))
    only_b = sorted(set(kb) - set(ka))
    common = set(ka) & set(kb)
    changed = [k for k in common if ka[k] != kb[k]]
    print('  local keys=%d  patch keys=%d  common=%d' % (len(ka), len(kb), len(common)))
    print('  只在本地(补丁缺)=%d  只在补丁=%d  交集里值不同=%d' % (len(only_a), len(only_b), len(changed)))
    print('  只在本地样例：%s' % only_a[:12])
    print('  值不同样例：%s' % [(k, ka[k][:20], kb[k][:20]) for k in changed[:4]])

    print('\n== builtInLangString（CSV） ==')
    ha, ra = csv_rows(a['builtInLangString'])
    hb, rb = csv_rows(b['builtInLangString'])
    only_a2 = sorted(set(ra) - set(rb))
    print('  header local=%r patch=%r' % (ha, hb))
    print('  local rows=%d  patch rows=%d  只在本地=%d' % (len(ra), len(rb), len(only_a2)))
    print('  只在本地样例：%s' % only_a2[:12])
    # jp 列（第 5 列，idx 4）在交集里的中文覆盖率
    jp_idx = 4
    n_zh = n_ja = 0
    for k in (set(ra) & set(rb)):
        v = rb[k][jp_idx] if len(rb[k]) > jp_idx else ''
        if any('\u4e00' <= ch <= '\u9fff' for ch in v):
            n_zh += 1
        elif any('\u3040' <= ch <= '\u30ff' for ch in v):
            n_ja += 1
    print('  补丁 jp 列：含汉字=%d 含假名=%d' % (n_zh, n_ja))
    return 0


if __name__ == '__main__':
    sys.exit(main())
