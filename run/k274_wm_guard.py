# -*- coding: utf-8 -*-
"""k274 —— 在 `refreshMarkNode` 上装「刷新后自动全隐」守护（Lua 侧，进程内持久）。

机制依据（本轮实测）：
  - `onEvent_refreshBaseInfo`(250) → `refreshAll`(259) → `refreshMarkNode(self, true)` 每 **60 s** 一次
  - 刷新前后 WaterMark 激活数不变（`pre=0/0 post=0/0`）⇒ 60 s 刷新**不点亮**水印
  - 场景内存在多份根（`[WaterMark]`×3 / `[VisiableWaterMark]`×2），`GameObject.Find` 只回第一个激活的

守护做法：
  ① 首次全量扫描（`FindObjectsOfType(t, includeInactive=true)`）建**引用缓存**
  ② 每次 refresh 之后只遍历缓存（几个对象，微秒级）→ activeSelf 为真就 SetActive(false)
  ③ 每 10 次 refresh 重建缓存（约 10 min），捡新实例；已销毁的引用从缓存里剔掉
  ④ 命中才打日志 `AZU_WM::GUARD@hid=..@cache=..`（不刷屏）

判据：回执 `guard=on cache=<n>`；随后 60 s 周期内若出现 GUARD 行即命中。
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
    "local cache={} "
    "local function rescan() "
    "cache={} "
    "local t=typeof(CS.UnityEngine.GameObject) "
    "local oks,a=pcall(function() return CS.UnityEngine.Object.FindObjectsOfType(t,true) end) "
    "if oks then for i=0,a.Length-1 do local g=a[i] local s=g.name "
    "if s=='[WaterMark]' or s=='[VisiableWaterMark]' then cache[#cache+1]=g end end end "
    "return #cache end "
    "rescan() "
    "local n=0 "
    "m[nm]=function(self,...) "
    "local r=cur(self,...) "
    "n=n+1 local hid=0 "
    "for i=#cache,1,-1 do "
    "local g=cache[i] "
    "local oks,as=pcall(function() return g.activeSelf end) "
    "if not oks then table.remove(cache,i) "
    "elseif as then g:SetActive(false) hid=hid+1 end end "
    "if n%10==0 then rescan() end "
    "if hid>0 then CS.UnityEngine.Debug.Log('AZU_WM::GUARD@hid='..tostring(hid)..'@cache='..tostring(#cache)) end "
    "return r end "
    "return 'guard=on cache='..tostring(#cache) "
    "end) if not ok then return 'ERR::'..tostring(res) end return res end)()"
)


def main():
    code = "CS.UnityEngine.Debug.Log('" + TAG + "' .. tostring(" + CODE + "))"
    print('code_len=%d' % len(code))
    if '|' in code or '"' in code:
        print('ERR|forbidden_char_in_chunk')
        return 2
    out = run_wm(code, wait=3.0)
    print('PAYLOAD|%s' % out)
    return 0 if out else 1


if __name__ == '__main__':
    sys.exit(main())
