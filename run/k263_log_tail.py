# -*- coding: utf-8 -*-
"""k263 —— 只打印 hotkey 日志的最后 N 行（避免整文件回灌前文）。"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LOGF = os.path.join(HERE, 'i18n_hotkey.log')


def main():
    n = 25
    for i, a in enumerate(sys.argv[1:]):
        if a == '--n':
            n = int(sys.argv[i + 2])
    lines = open(LOGF, encoding='utf-8').read().splitlines()
    print('lines=%d' % len(lines))
    for line in lines[-n:]:
        print(line[:300])
    return 0


if __name__ == '__main__':
    sys.exit(main())
