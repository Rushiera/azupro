"""resources.assets 里 appConfig 段的语言字段对比（只读，单次整读，命中上限 8）。"""
import os
import re
import sys

NEEDLE = b'supportedLanguage'
KEYS = ['channel', 'region', 'language', 'supportedLanguage', 'appVersion',
        'assetVersion', 'resVersion', 'platformAppSecret']


def show(path):
    data = open(path, 'rb').read()
    print('\n=== %s (%d B, sha? 略)' % (os.path.basename(path), len(data)))
    offs = []
    i = data.find(NEEDLE)
    while i >= 0 and len(offs) < 8:
        offs.append(i)
        i = data.find(NEEDLE, i + 1)
    print('  hits=%d' % len(offs))
    for off in offs[:4]:
        seg = data[max(0, off - 700):off + 700]
        txt = re.sub(rb'[^\x20-\x7e]', b'.', seg).decode('ascii')
        print('  off=%d' % off)
        for k in KEYS:
            m = re.search(r'"%s"\s*:\s*("([^"]{0,120})"|\[[^\]]{0,160}\]|-?\d+)' % k, txt)
            if m:
                print('    %-18s = %s' % (k, m.group(1)[:160]))
        p = txt.find('supportedLanguage')
        print('    left : %s' % txt[max(0, p - 260):p])
    return


if __name__ == '__main__':
    for p in sys.argv[1:]:
        if os.path.isfile(p):
            show(p)
        else:
            print('缺文件：%s' % p)
