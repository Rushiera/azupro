"""在 resources.assets 里定位 appConfig 的 JSON 段并对比两份（只读）。

判据：找到 `"supportedLanguage"` 前后各 400 字节，打印语言相关字段的键值；
两份文件的差异 = 汉化补丁对「语言开关」做的唯一改动。
"""
import json
import os
import re
import sys

NEEDLE = b'"supportedLanguage"'
KEYS = ['channel', 'region', 'language', 'supportedLanguage', 'appVersion',
        'assetVersion', 'platformAppSecret', 'resVersion']


def scan(path):
    size = os.path.getsize(path)
    with open(path, 'rb') as f:
        # 命中可能多处：全扫（48 MB 可承受）
        blobs = []
        start = 0
        while True:
            f.seek(start)
            chunk = f.read(1 << 23)
            if not chunk:
                break
            i = chunk.find(NEEDLE)
            while i >= 0:
                blobs.append(start + i)
                i = chunk.find(NEEDLE, i + 1)
            start += len(chunk) - len(NEEDLE)
            if start >= size:
                break
    out = []
    for off in blobs:
        with open(path, 'rb') as f:
            f.seek(max(0, off - 600))
            seg = f.read(1200)
        out.append((off, seg))
    return out


def show(path):
    print('\n=== %s (%d B)' % (os.path.basename(path), os.path.getsize(path)))
    for off, seg in scan(path):
        # 粗略切出前后两段可打印文本
        txt = re.sub(rb'[^\x20-\x7e]', b'.', seg).decode('ascii')
        print('  off=%d' % off)
        for k in KEYS:
            m = re.search(r'"%s"\s*:\s*("([^"]*)"|\[[^\]]*\]|\d+)' % k, txt)
            if m:
                print('    %-18s = %s' % (k, m.group(1)[:120]))
        print('    ctx_head=%s' % txt[max(0, txt.find('supportedLanguage') - 220):txt.find('supportedLanguage')])
    return


if __name__ == '__main__':
    for p in sys.argv[1:]:
        if os.path.isfile(p):
            show(p)
        else:
            print('缺文件：%s' % p)
