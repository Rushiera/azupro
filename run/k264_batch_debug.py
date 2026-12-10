# -*- coding: utf-8 -*-
"""k264 —— 定位 `changed=-1`：把当前屏的 pair 按不同批大小逐批发，打印每批结果。

判据：某档开始 `ret=-1` ⇒ 那档源码字节就是 agent 的上限（或该批里有坏串）。
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import i18n_live as IL      # noqa: E402
import i18n_hotkey as HK    # noqa: E402


def run_plan(pairs, max_bytes):
    frags = []
    size = 0
    batches = []
    for o, n in pairs:
        frag = '{%s,%s}' % (IL.lua_lit(o), IL.lua_lit(n))
        if frags and size + len(frag) > max_bytes:
            batches.append(frags)
            frags, size = [], 0
        frags.append(frag)
        size += len(frag) + 1
    if frags:
        batches.append(frags)
    return batches


def main():
    table = HK.load_table()
    items = IL.scan() or []
    pairs, miss = IL.build_pairs(items, table)
    print('texts=%d pairs=%d miss=%d' % (len(items), len(pairs), len(miss)))
    for mb in (2000, 4000, 8000):
        batches = run_plan(pairs, mb)
        print('-- max_bytes=%d batches=%d' % (mb, len(batches)))
        for i, b in enumerate(batches):
            size = len(','.join(b))
            t0 = time.time()
            ret = IL._batch_lua(b)
            ms = int((time.time() - t0) * 1000)
            print('   b%d n=%d bytes=%d ms=%d ret=%s' % (i, len(b), size, ms, ret))
            if ret < 0:
                print('   first_frag=%s' % b[0][:200])
                print('   invout=%s' % (str(IL.cmd({'cmd': 'invout'}))[:200],))
            time.sleep(0.2)
        break
    return 0


if __name__ == '__main__':
    sys.exit(main())
