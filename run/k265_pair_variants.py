# -*- coding: utf-8 -*-
"""k265 —— 单条失败对定位：同一 pair 拆成「长旧短新 / 短旧长新 / 原样」三种，逐条发。

判据：哪一档失败 ⇒ 是旧串还是新串导致的（不是长度、不是 agent 忙）。
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import i18n_live as IL      # noqa: E402
import i18n_hotkey as HK    # noqa: E402


def send(tag, o, n):
    frag = '{%s,%s}' % (IL.lua_lit(o), IL.lua_lit(n))
    t0 = time.time()
    c = IL._batch_lua([frag])
    ms = int((time.time() - t0) * 1000)
    print('%-8s frag=%-5d ms=%-4d ret=%s' % (tag, len(frag), ms, c))
    return c


def main():
    table = HK.load_table()
    items = IL.scan() or []
    pairs, miss = IL.build_pairs(items, table)
    print('texts=%d pairs=%d miss=%d' % (len(items), len(pairs), len(miss)))
    if not pairs:
        return 0
    o, n = pairs[0]
    print('OLD len=%d %r' % (len(o), o[:40]))
    print('NEW len=%d %r' % (len(n), n[:40]))
    send('A_orig', o, n)
    time.sleep(0.3)
    send('B_shortNew', o, 'X')
    time.sleep(0.3)
    send('C_shortOld', 'X', n)
    time.sleep(0.3)
    send('D_sameNew', o, o)
    return 0


if __name__ == '__main__':
    sys.exit(main())
