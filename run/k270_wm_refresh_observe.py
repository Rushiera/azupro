# -*- coding: utf-8 -*-
"""k270 —— 观察 `refreshMarkNode` 每次调用前后「场景里有多少个 WaterMark 节点、几个是激活的」。

背景（k264 钩子实测）：`onEvent_refreshBaseInfo` → `refreshAll` → `refreshMarkNode(self, true)`
每 **60 秒**跑一次（06:04:48 / 06:05:48 / 06:06:48），参数第二项恒为 `true`。

本脚本把钩子升级为「前置快照 + 后置快照」，直接回答：刷新是**建节点**、**重新激活**、还是**什么也没做**。
判据：日志出现 `AZU_WM::RN@pre=<总数>/<激活数>@post=<总数>/<激活数>`；
 `pre→post` 激活数 0→N 即「刷新会重新点亮水印」；两值不变即「刷新与显隐无关」。

还原：`m.refreshMarkNode = m.refreshMarkNode_orig`（同 k264 的幂等约定）。
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from k260_wm_probe import run_wm, TAG   # noqa: E402

CODE = (
    "(function() local ok,res=pcall(function() "
    "local m=package.loaded['ui.manager.waterMark.waterMarkManager'] "
    "local nm='refreshMarkNode' "
    "local cur=m[nm..'_orig'] or m[nm] "
    "if type(cur)~='function' then return 'MISSING' end "
    "rawset(m,nm..'_orig',cur) "
    "local function snap() "
    "local a=CS.UnityEngine.Object.FindObjectsOfType(typeof(CS.UnityEngine.GameObject)) "
    "local c=0 local on=0 "
    "for i=0,a.Length-1 do local g=a[i] local s=g.name "
    "if s and string.find(string.lower(s),'watermark',1,true) then c=c+1 if g.activeSelf then on=on+1 end end end "
    "return tostring(c)..'/'..tostring(on) end "
    "m[nm]=function(self,...) "
    "local pre=snap() "
    "local r=cur(self,...) "
    "local post=snap() "
    "CS.UnityEngine.Debug.Log('AZU_WM::RN@pre='..pre..'@post='..post..'@argc='..tostring(select('#',...))) "
    "return r end "
    "return 'installed' "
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
