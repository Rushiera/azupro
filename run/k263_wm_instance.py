# -*- coding: utf-8 -*-
"""k263 —— 找水印管理器的实例（只读）。

背景（k260/k261/k262 实测）：
  模块真名 `ui.manager.waterMark.waterMarkManager`，类表 23 个键，
  关键方法 `refreshMarkNode`(129-162) / `refreshTestWaterMark`(165-199) /
  `creatMarkList`(202-208) / `setActiveVisiableWaterMark`(275-284) / `refreshAll`(258-262)。

本脚本：在 `package.loaded` 一层内找 `getmetatable(v).__index == 类表` 的对象（xLua 实例形态），
命中即说明该模块名就是实例容器，可直接触发 `refreshAll` 做一次自带复现。

判据：回执 `HIT=` 列表非空；为空则实例在别的容器里（下一步只能 hook 等事件）。
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from k260_wm_probe import run_wm, TAG   # noqa: E402

CODE = (
    "(function() local ok,res=pcall(function() "
    "local m=package.loaded['ui.manager.waterMark.waterMarkManager'] "
    "local hit={} local n=0 local scanned=0 "
    "for k,v in pairs(package.loaded) do "
    "scanned=scanned+1 "
    "if type(v)=='table' then "
    "n=n+1 "
    "local okm,mt=pcall(getmetatable,v) "
    "if okm and mt and type(mt)=='table' and mt.__index==m then hit[#hit+1]=tostring(k) end "
    "end end "
    "table.sort(hit) "
    "return 'scanned='..tostring(scanned)..'@tables='..tostring(n)..'@HIT='..table.concat(hit,',') "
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
