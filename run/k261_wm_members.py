# -*- coding: utf-8 -*-
"""k261 —— 水印模块成员表（只读）。

前置事实（k260 实测）：真名是 `ui.manager.waterMark.waterMarkManager`（在 `package.loaded`），
不是全局 `waterMarkManager`；全局扫描 `G=` 为空。

本脚本读它的成员表 + 元表 + 单例字段，用来判「哪些方法是建节点 / 显示 / 刷新」。
判据：回执给 `T=table` + `K=` 成员清单；`exc=0x0`，且日志出现本脚本标记 `AZU_WM::`。
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from k260_wm_probe import run_wm, TAG   # noqa: E402

MOD = 'ui.manager.waterMark.waterMarkManager'

CODE = (
    "(function() local ok,res=pcall(function() "
    "local out={} "
    "local m=package.loaded['%s'] "
    "out[#out+1]='T='..type(m) "
    "if type(m)=='table' then "
    "local ks={} local n=0 "
    "for k,v in pairs(m) do n=n+1 ks[#ks+1]=tostring(k)..'='..type(v) end "
    "table.sort(ks) "
    "out[#out+1]='N='..tostring(n) "
    "out[#out+1]='K='..table.concat(ks,',') "
    "local mt=getmetatable(m) "
    "out[#out+1]='MT='..(mt and type(mt) or 'nil') "
    "if mt then local mk={} for k,v in pairs(mt) do mk[#mk+1]=tostring(k)..'='..type(v) end table.sort(mk) out[#out+1]='MK='..table.concat(mk,',') end "
    "end "
    "return table.concat(out,'@') "
    "end) if not ok then return 'ERR::'..tostring(res) end return res end)()"
) % MOD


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
