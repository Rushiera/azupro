# -*- coding: utf-8 -*-
"""k266 —— 批块长度上限的干净测量（不碰屏上文本）。

用不存在的旧串 + 逐渐变长的中文新串，测 `_batch_lua` 在哪个源码字节数开始失败。
判据：第一档 `ret=-1` 的字节数就是安全上限（留 20% 余量）。
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import i18n_live as IL  # noqa: E402

FILLER = '这是一段用来撑长度的中文测试文本，用来测量 Lua 源码的长度上限。'


def main():
    for chars in (20, 60, 120, 200, 320):
        new = (FILLER * 20)[:chars]
        frag = '{%s,%s}' % (IL.lua_lit('__azu_none_len__'), IL.lua_lit(new))
        t0 = time.time()
        c = IL._batch_lua([frag])
        ms = int((time.time() - t0) * 1000)
        print('chars=%-4d frag=%-5d ms=%-4d ret=%s' % (chars, len(frag), ms, c))
        time.sleep(0.3)
    return 0


if __name__ == '__main__':
    sys.exit(main())
