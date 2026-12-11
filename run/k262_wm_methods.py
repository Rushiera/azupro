# -*- coding: utf-8 -*-
"""k262 —— 水印方法定位（只读）：用 `debug.getinfo(f,'S')` 拿每个方法的 chunk 源名与行范围。

用途：把「哪个方法建节点 / 哪个方法显示」定位到具体 Lua 文件与行号，
再决定是读 bundle 源码（静态）还是 hook 观察（动态）。

判据：回执给 13 个方法各自的 `source:line-line`；MISSING 表示该类表里没有该键。
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from k260_wm_probe import run_wm, TAG   # noqa: E402

MOD = 'ui.manager.waterMark.waterMarkManager'
FNS = ['initialize', 'ctor', 'creatMarkList', 'refreshMarkNode', 'refreshTestWaterMark',
       'setActiveVisiableWaterMark', 'refreshAll', 'dispose', 'onEvent_enterGame',
       'onEvent_refreshBaseInfo', 'setCameraAndRender', 'setTextureUV', 'refreshNetworkInfoRoot']

CODE = (
    "(function() local ok,res=pcall(function() "
    "local out={} "
    "local m=package.loaded['" + MOD + "'] "
    "local fns={"
    + ','.join("'%s'" % f for f in FNS) +
    "} "
    "for i=1,#fns do "
    "local f=m[fns[i]] "
    "if type(f)=='function' then "
    "local info=debug.getinfo(f,'S') "
    "out[#out+1]=fns[i]..'@'..tostring(info.source)..':'..tostring(info.linedefined)..'-'..tostring(info.lastlinedefined) "
    "else out[#out+1]=fns[i]..'@MISSING' end end "
    "return table.concat(out,'@') "
    "end) if not ok then return 'ERR::'..tostring(res) end return res end)()"
)


def main():
    code = "CS.UnityEngine.Debug.Log('" + TAG + "' .. tostring(" + CODE + "))"
    print('code_len=%d' % len(code))
    if '|' in code or '"' in code:
        print('ERR|forbidden_char_in_chunk')
        return 2
    out = run_wm(code, wait=2.0)
    print('PAYLOAD|%s' % out)
    return 0 if out else 1


if __name__ == '__main__':
    sys.exit(main())
