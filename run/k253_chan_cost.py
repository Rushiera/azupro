# -*- coding: utf-8 -*-
"""k253 —— 通道成本实测：`scan` / 单条 `set_one` / 批量 `set_many` 各一次。

为什么量：`#171` 的真问题是「按了没立刻应用」，而旧路径每条命中一次 `invoke` + 日志等待。
判据：`ONE` 与 `SCAN` 的 ms 就是这个通道的固定成本；`MANY(n)` 的 ms 应显著小于 `ONE×n`。
本脚本用**不存在的 pair** 量 `set_one`（不落任何改动），`set_many` 用同屏真实 pair。
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import i18n_live as IL  # noqa: E402

TABLE = os.path.join(HERE, 'i18n_live.json')


def main():
    t0 = time.time()
    items = IL.scan() or []
    print('SCAN  ms=%-5d texts=%d' % (int((time.time() - t0) * 1000), len(items)))
    t0 = time.time()
    n = IL.set_one('__azu_probe_none__', '__azu_probe_none2__')
    print('ONE   ms=%-5d hits=%s' % (int((time.time() - t0) * 1000), n))
    table = json.load(open(TABLE, encoding='utf-8'))
    pairs = [(s, table[s]) for s in items if s in table][:4]
    if pairs:
        t0 = time.time()
        c = IL.set_many(pairs)
        print('MANY  ms=%-5d n=%d changed=%s' % (int((time.time() - t0) * 1000), len(pairs), c))
        print('  ratio=%.2f ms/pair' % (((time.time() - t0) * 1000) / max(1, len(pairs))))
    return 0


if __name__ == '__main__':
    sys.exit(main())
