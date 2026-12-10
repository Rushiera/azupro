# -*- coding: utf-8 -*-
"""k255 —— 批块大小上限实测：一次 `DoString` 能塞多少字节（不命中任何文本，纯传输/解析成本）。

做法：用不存在的 ASCII pair 拼出 4 KB / 8 KB / 12 KB 三档，逐档发一次，量 `ms` 与 `exc`。
判据：`OK` 的最后一档就是安全上限；超过上限表现为 `EXC`（如被 agent 截断 → Lua 语法错）。
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import i18n_live as IL  # noqa: E402


def build(n):
    frags = []
    for i in range(n):
        o = '__azu_none_%04d__' % i
        frags.append('{%s,%s}' % (IL.lua_lit(o), IL.lua_lit(o + 'x')))
    return frags


def main():
    for n in (20, 60, 120, 200):
        frags = build(n)
        size = len(','.join(frags))
        t0 = time.time()
        c = IL._batch_lua(frags)
        ms = int((time.time() - t0) * 1000)
        print('n=%-4d bytes=%-6d ms=%-5d ret=%s' % (n, size, ms, c))
        time.sleep(0.2)
    return 0


if __name__ == '__main__':
    sys.exit(main())
