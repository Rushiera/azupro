# -*- coding: utf-8 -*-
"""k264 —— 水印三个关键方法装观察钩子（只记录，不改行为）。

为什么是这三个（k262 行号实测）：
  `setActiveVisiableWaterMark`(275-284) —— 名字即「设置可见水印的激活态」，最可能是显示开关
  `refreshMarkNode`(129-162)           —— 刷新水印节点，可能自己 SetActive(true)
  `creatMarkList`(202-208)             —— 建水印条目列表，重建即意味着「又回来了」

钩子行为：每次调用打一条 `AZU_WM::CALL@<名>@n=..@argc=..@args=..@tb=..`（前 12 次带调用栈摘要），
然后**原样调用原函数**（`return f(...)`），不改任何语义。

幂等：原函数存 `<名>_orig`；重复跑会先还原再装，不会叠加。
判据：回执 `setActiveVisiableWaterMark=wrapped` 等三项；游戏行为不变。
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from k260_wm_probe import run_wm, TAG   # noqa: E402

CODE = (
    "(function() local ok,res=pcall(function() "
    "local m=package.loaded['ui.manager.waterMark.waterMarkManager'] "
    "local names={'setActiveVisiableWaterMark','refreshMarkNode','creatMarkList'} "
    "local out={} "
    "for i=1,#names do "
    "local nm=names[i] "
    "local cur=m[nm] "
    "local orig=m[nm..'_orig'] "
    "if type(orig)=='function' then cur=orig end "
    "if type(cur)~='function' then out[#out+1]=nm..'=missing' else "
    "rawset(m,nm..'_orig',cur) "
    "local cnt=0 "
    "m[nm]=function(...) "
    "cnt=cnt+1 "
    "local n=select('#',...) local s='' "
    "for j=1,(n<3 and n or 3) do s=s..tostring((select(j,...)))..',' end "
    "local tb='' "
    "if cnt<=12 then local t=debug.traceback('',2) t=string.gsub(t,'%s+',' ') tb=string.sub(t,1,400) end "
    "CS.UnityEngine.Debug.Log('AZU_WM::CALL@'..nm..'@n='..tostring(cnt)..'@argc='..tostring(n)..'@args='..s..'@tb='..tb) "
    "return cur(...) "
    "end "
    "out[#out+1]=nm..'=wrapped' end end "
    "return table.concat(out,';') "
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
